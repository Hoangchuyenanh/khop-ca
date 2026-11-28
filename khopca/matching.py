"""Rank equal-amount credits and abstain when evidence is weak or contested."""

from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from math import isfinite
import os
from pathlib import Path
import re
from threading import Lock
from typing import Literal, Protocol, TypedDict
import unicodedata

from rapidfuzz.fuzz import WRatio


MODEL_NAME = "intfloat/multilingual-e5-small"
MODEL_REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"

Method = Literal["hybrid", "lexical", "exact"]
Status = Literal["suggested", "review", "unmatched"]

_ORDER_TOKEN = r"[a-z0-9][a-z0-9_.-]*"
_MEMO_ID_TOKEN = re.compile(rf"(?<![\w.-]){_ORDER_TOKEN}(?![\w.-])")
_LABELLED_ID = re.compile(
    rf"\b(?:m[ãa]\s+[đd][ơo]n(?:\s+s[ốo])?|order\s+(?:id|no\.?|number|code))"
    rf"(?:\s*[:#]\s*|\s+)({_ORDER_TOKEN})(?![\w.-])"
)
_GENERIC_TOKENS = frozenset(
    "anh bank banking cam chi ck con cua da dich don dong em for gd giao gui hang ib ich khoan "
    "ma mb mbbank mbvcb momo nap nd ngan neu nganhang nha nhe no noi number on order pay payment "
    "phi qr ref shop so thank thanks thanh tien tk toan tra trans transaction transfer tu vcb vn "
    "vnd you chuyen dung sms stk nap rut thanhcong".split()
)


class Order(TypedDict):
    order_id: str
    created_at: str
    amount_vnd: int
    note: str


class Transaction(TypedDict):
    transaction_id: str
    booked_at: str
    direction: Literal["credit", "debit"]
    amount_vnd: int
    memo: str


class Candidate(TypedDict):
    order_id: str
    score: float
    semantic_score: float | None
    lexical_score: float | None
    signals: list[str]


class Analysis(TypedDict):
    transaction_id: str
    status: Status
    reason_code: str
    candidates: list[Candidate]


class Encoder(Protocol):
    def encode(self, texts: list[str]) -> Sequence[Sequence[float]]: ...


class ModelUnavailableError(RuntimeError):
    """Hybrid inference could not obtain model embeddings."""


class E5Encoder:
    """Run the pinned E5 model on CPU, with offline loading for a local snapshot."""

    def __init__(self, model_path: str | None = None):
        if model_path is not None:
            path = Path(model_path).expanduser()
            if not path.is_dir():
                raise ModelUnavailableError("The configured local E5 model directory is unavailable")
            model_name = str(path.resolve())
        else:
            model_name = MODEL_NAME

        try:
            os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
            import torch
            from sentence_transformers import SentenceTransformer

            torch.set_num_threads(2)
            try:
                torch.set_num_interop_threads(1)
            except RuntimeError:
                # PyTorch allows setting this once before any inter-op work.
                pass
            self._model = SentenceTransformer(
                model_name,
                device="cpu",
                revision=MODEL_REVISION if model_path is None else None,
                local_files_only=model_path is not None,
                trust_remote_code=False,
                model_kwargs={"use_safetensors": True},
            )
        except Exception as error:
            raise ModelUnavailableError("Could not load the E5 model") from error
        self._lock = Lock()

    def encode(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        try:
            with self._lock:
                vectors = self._model.encode(
                    texts,
                    batch_size=16,
                    normalize_embeddings=True,
                    convert_to_numpy=True,
                    show_progress_bar=False,
                )
            return vectors.tolist()
        except Exception as error:
            raise ModelUnavailableError("Could not run E5 inference") from error


@dataclass(frozen=True)
class MatchThresholds:
    lexical_min: float = 0.78
    lexical_margin: float = 0.24
    hybrid_min: float = 0.81
    hybrid_margin: float = 0.018
    semantic_weight: float = 0.925

    def __post_init__(self) -> None:
        values = (self.lexical_min, self.lexical_margin, self.hybrid_min, self.hybrid_margin, self.semantic_weight)
        if any(not 0 <= value <= 1 for value in values):
            raise ValueError("Match thresholds and semantic weight must be in [0, 1]")


@dataclass
class _Decision:
    status: Status
    reason: str
    candidates: list[Candidate]
    claims: tuple[str, ...] = ()


def _normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def _accent_fold(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.replace("đ", "d"))
    return "".join(character for character in decomposed if not unicodedata.combining(character))


def _tokens(folded: str) -> list[str]:
    return re.findall(r"[^\W_]+", folded)


def _informative(text: str) -> bool:
    return any(len(token) > 1 and token.isalpha() and token not in _GENERIC_TOKENS for token in _tokens(text))


def _known_id(token: str, by_id: dict[str, list[Order]]) -> str | None:
    # A final full stop can be punctuation, but keep it when it belongs to an imported ID.
    if token in by_id:
        return token
    without_period = token.rstrip(".")
    if without_period in by_id:
        return without_period
    return None


def _candidate(
    order: Order,
    *,
    score: float = 0.0,
    semantic: float | None = None,
    lexical: float | None = None,
    exact: bool = False,
) -> Candidate:
    signals = ["same_amount"]
    if exact:
        signals.append("exact_id")
    if lexical is not None and lexical > 0:
        signals.append("lexical")
    if semantic is not None and semantic > 0:
        signals.append("semantic")
    return {
        "order_id": order["order_id"],
        "score": score,
        "semantic_score": semantic,
        "lexical_score": lexical,
        "signals": signals,
    }


class Matcher:
    """Analyze one imported shift, keeping ranking scores in [0, 1]."""

    def __init__(self, encoder: Encoder | None = None, *, thresholds: MatchThresholds | None = None):
        self._encoder = encoder
        self._encoder_lock = Lock()
        self.thresholds = thresholds if thresholds is not None else MatchThresholds()

    def analyze(
        self, orders: list[Order], transactions: list[Transaction], method: Method = "hybrid"
    ) -> list[Analysis]:
        if method not in ("exact", "lexical", "hybrid"):
            raise ValueError(f"Unsupported matching method: {method}")

        by_amount: dict[int, list[Order]] = defaultdict(list)
        by_id: dict[str, list[Order]] = defaultdict(list)
        for order in sorted(orders, key=lambda row: (_normalize(row["order_id"]), row["order_id"])):
            by_amount[order["amount_vnd"]].append(order)
            by_id[_normalize(order["order_id"])].append(order)
        notes = {order["order_id"]: _normalize(order["note"]) for order in orders}
        memos = [_normalize(transaction["memo"]) for transaction in transactions]

        decisions: dict[int, _Decision] = {}
        rankable: dict[int, list[Order]] = {}
        for index, (transaction, memo) in enumerate(zip(transactions, memos, strict=True)):
            eligible = by_amount.get(transaction["amount_vnd"], [])
            if transaction["direction"] != "credit":
                decisions[index] = _Decision("unmatched", "non_credit", [])
            elif not eligible:
                decisions[index] = _Decision("unmatched", "no_equal_amount", [])
            else:
                decision = self._apply_rules(memo, eligible, by_id, method)
                if decision is None:
                    rankable[index] = eligible
                else:
                    decisions[index] = decision

        vectors = self._embed(memos, notes, rankable) if method == "hybrid" and rankable else {}
        for index, eligible in rankable.items():
            decisions[index] = self._rank(memos[index], eligible, notes, vectors, method)

        claims = Counter(order_id for decision in decisions.values() for order_id in decision.claims)
        analyses: list[Analysis] = []
        for index, transaction in enumerate(transactions):
            decision = decisions[index]
            if decision.status == "suggested" and any(claims[order_id] > 1 for order_id in decision.claims):
                decision.status = "review"
                decision.reason = "competing_transactions"
            analyses.append({
                "transaction_id": transaction["transaction_id"],
                "status": decision.status,
                "reason_code": decision.reason,
                "candidates": decision.candidates,
            })
        return analyses

    def _apply_rules(
        self,
        memo: str,
        eligible: list[Order],
        by_id: dict[str, list[Order]],
        method: Method,
    ) -> _Decision | None:
        labelled_ids = {_known_id(token, by_id) for token in _LABELLED_ID.findall(memo)}
        matched_ids = {code for code in labelled_ids if code is not None}
        for token in _MEMO_ID_TOKEN.findall(memo):
            # An unlabelled word or number can be an item, quantity or payment amount.
            if any(character.isalpha() for character in token) and any(character.isdecimal() for character in token):
                code = _known_id(token, by_id)
                if code is not None:
                    matched_ids.add(code)
        has_unknown_id = None in labelled_ids
        referenced = [order for order in eligible if _normalize(order["order_id"]) in matched_ids]
        ordered = referenced + [order for order in eligible if order not in referenced]
        candidates = [
            _candidate(order, score=1.0, exact=True) if order in referenced else _candidate(order)
            for order in ordered[:2]
        ]
        claims = tuple(order["order_id"] for order in referenced)
        if matched_ids:
            if len(matched_ids) > 1 or has_unknown_id or any(len(by_id[code]) > 1 for code in matched_ids):
                return _Decision("review", "conflicting_ids", candidates, claims)
            if not referenced:
                return _Decision("review", "id_amount_mismatch", candidates)
            return _Decision("suggested", "exact_id", candidates[:1], claims)
        if has_unknown_id:
            return _Decision("review", "unknown_order_id", candidates)
        if not _informative(_accent_fold(memo)):
            return _Decision("review", "generic_memo", candidates)
        if method == "exact":
            return _Decision("review", "insufficient_evidence", candidates)
        return None

    def _embed(
        self, memos: list[str], notes: dict[str, str], rankable: dict[int, list[Order]]
    ) -> dict[str, Sequence[float]]:
        inputs: dict[str, None] = {}
        for index, orders in rankable.items():
            if any(notes[order["order_id"]] for order in orders):
                inputs[f"query: {memos[index]}"] = None
            for order in orders:
                note = notes[order["order_id"]]
                if note:
                    inputs[f"passage: {note}"] = None
        if not inputs:
            return {}

        try:
            with self._encoder_lock:
                if self._encoder is None:
                    self._encoder = E5Encoder()
            vectors = dict(zip(inputs, self._encoder.encode(list(inputs)), strict=True))
            dimensions = {len(vector) for vector in vectors.values()}
            if len(dimensions) != 1 or 0 in dimensions:
                raise ValueError("Embeddings must share a nonzero dimension")
            if any(not isfinite(component) for vector in vectors.values() for component in vector):
                raise ValueError("Embedding components must be finite")
            return vectors
        except ModelUnavailableError:
            raise
        except Exception as error:
            raise ModelUnavailableError("Could not encode matching evidence") from error

    def _rank(
        self,
        memo: str,
        eligible: list[Order],
        notes: dict[str, str],
        vectors: dict[str, Sequence[float]],
        method: Method,
    ) -> _Decision:
        query_words = " ".join(_tokens(_accent_fold(memo)))
        query = vectors.get(f"query: {memo}")
        ranked: list[Candidate] = []
        for order in eligible:
            note = notes[order["order_id"]]
            if not note:
                ranked.append(_candidate(order))
                continue
            note_words = " ".join(_tokens(_accent_fold(note)))
            lexical = WRatio(query_words, note_words) / 100.0
            semantic = None
            score = lexical
            if method == "hybrid" and query is not None:
                passage = vectors[f"passage: {note}"]
                similarity = sum(left * right for left, right in zip(query, passage, strict=True))
                semantic = min(1.0, max(0.0, similarity))
                weight = self.thresholds.semantic_weight
                score = weight * semantic + (1.0 - weight) * lexical
            ranked.append(_candidate(order, score=score, semantic=semantic, lexical=lexical))
        ranked.sort(key=lambda candidate: -candidate["score"])

        if method == "hybrid":
            minimum, margin = self.thresholds.hybrid_min, self.thresholds.hybrid_margin
        else:
            minimum, margin = self.thresholds.lexical_min, self.thresholds.lexical_margin
        top = ranked[0]
        if top["score"] == 0 or top["score"] < minimum:
            return _Decision("review", "insufficient_evidence", ranked[:2])
        contenders = tuple(
            candidate["order_id"]
            for candidate in ranked
            if candidate["score"] > 0 and top["score"] - candidate["score"] <= margin
        )
        if len(contenders) > 1:
            return _Decision("review", "ambiguous", ranked[:2], contenders)
        return _Decision("suggested", "ranked_match", ranked[:2], contenders)
