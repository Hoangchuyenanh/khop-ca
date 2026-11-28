import csv
import io
import re
from datetime import datetime, timedelta

MAX_FILE_BYTES = 128 * 1024
MAX_ROWS = 100
MAX_NOTE_LENGTH = 240
FIELDS = {
    "orders": ("order_id", "created_at", "amount_vnd", "note"),
    "transactions": ("transaction_id", "booked_at", "direction", "amount_vnd", "memo"),
}
CSV_NAMES = {"orders": "CSV đơn hàng", "transactions": "CSV bảng thu"}
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,39}", re.ASCII)
LOCAL_TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}[ T][0-9]{2}:[0-9]{2}(?::[0-9]{2})?(?:\+07:00)?")
VND = re.compile(r"[0-9]{1,12}", re.ASCII)


class CsvError(ValueError):
    pass


def parse_csv(blob: bytes, kind: str) -> list[dict]:
    label = CSV_NAMES[kind]
    if len(blob) > MAX_FILE_BYTES:
        raise CsvError(f"{label} vượt quá 128 KB.")
    try:
        text = blob.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise CsvError(f"{label} cần được lưu theo định dạng CSV UTF-8.") from exc

    fields = FIELDS[kind]
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    seen = set()
    rows = []
    try:
        header = next(reader, [])
        if len(header) != len(fields) or set(map(str.strip, header)) != set(fields):
            raise CsvError(f"{label} cần các cột {', '.join(fields)}.")
        header = [column.strip() for column in header]
        for values in reader:
            if not values or (len(values) == 1 and not values[0].strip()):
                continue
            line = reader.line_num
            if len(values) != len(fields):
                raise CsvError(f"{label}, dòng {line}: số cột chưa đúng mẫu.")
            if len(rows) >= MAX_ROWS:
                raise CsvError(f"{label} chỉ hỗ trợ tối đa {MAX_ROWS} dòng.")
            row = _normalize_row(dict(zip(header, values)), kind, line)
            row_id = row[fields[0]]
            if row_id.casefold() in seen:
                raise CsvError(f"{label}, dòng {line}: mã {row_id} xuất hiện nhiều lần.")
            seen.add(row_id.casefold())
            rows.append(row)
    except csv.Error as exc:
        raise CsvError(f"{label}, gần dòng {reader.line_num}: dấu phẩy hoặc dấu nháy chưa đúng định dạng.") from exc
    return rows


def _normalize_row(row: dict, kind: str, line: int) -> dict:
    label = f"{CSV_NAMES[kind]}, dòng {line}"
    id_field, date_field = FIELDS[kind][:2]
    note_field = FIELDS[kind][-1]
    row = {key: value.strip() for key, value in row.items()}
    if not IDENTIFIER.fullmatch(row[id_field]):
        raise CsvError(f"{label}: mã cần 1–40 ký tự chữ, số, dấu chấm, gạch nối hoặc gạch dưới.")
    if not LOCAL_TIME.fullmatch(row[date_field]):
        raise CsvError(f"{label}: dùng giờ Việt Nam dạng YYYY-MM-DD HH:MM:SS.")
    try:
        row[date_field] = datetime.fromisoformat(row[date_field]).replace(tzinfo=None).isoformat()
    except ValueError as exc:
        raise CsvError(f"{label}: ngày hoặc giờ không hợp lệ.") from exc
    if not VND.fullmatch(row["amount_vnd"]) or int(row["amount_vnd"]) <= 0:
        raise CsvError(f"{label}: số tiền phải là số nguyên VND dương, ví dụ 120000.")
    row["amount_vnd"] = int(row["amount_vnd"])
    if len(row[note_field]) > MAX_NOTE_LENGTH or "\x00" in row[note_field]:
        raise CsvError(f"{label}: nội dung chỉ hỗ trợ tối đa {MAX_NOTE_LENGTH} ký tự văn bản.")
    if kind == "transactions":
        row["direction"] = row["direction"].lower()
        if row["direction"] not in ("credit", "debit"):
            raise CsvError(f"{label}: direction phải là credit (tiền vào) hoặc debit (tiền ra).")
    return row


def validate_shift(orders: list[dict], transactions: list[dict]) -> None:
    dates = [row["created_at"] for row in orders] + [row["booked_at"] for row in transactions]
    if dates and datetime.fromisoformat(max(dates)) - datetime.fromisoformat(min(dates)) > timedelta(hours=24):
        raise CsvError("Hai tệp cần thuộc cùng một ca bán, trong phạm vi tối đa 24 giờ.")


def _safe_cell(value: str) -> str:
    if value and (value[0] in "\t\r\n" or value.lstrip().startswith(("=", "+", "-", "@"))):
        return "'" + value
    return value


def report_csv(state: dict) -> bytes:
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow((
        "Trạng thái", "Mã giao dịch", "Giờ ghi sổ", "Chiều giao dịch", "Số tiền giao dịch (VND)",
        "Lời nhắn chuyển khoản", "Mã đơn", "Giờ tạo đơn", "Tổng tiền đơn (VND)", "Ghi chú đơn",
    ))
    orders = {order["order_id"]: order for order in state["orders"]}
    decisions = {decision["transaction_id"]: decision for decision in state["decisions"]}
    matched = set()
    for tx in state["transactions"]:
        decision = decisions.get(tx["transaction_id"], {})
        order = orders.get(decision.get("order_id")) or {}
        if order:
            status = "Đã ghép"
            matched.add(order["order_id"])
        elif decision.get("action") == "defer":
            status = "Để kiểm tra"
        elif tx["direction"] == "debit":
            status = "Tiền ra"
        else:
            status = "Chưa ghép"
        writer.writerow((
            status, tx["transaction_id"], tx["booked_at"],
            "Tiền vào" if tx["direction"] == "credit" else "Tiền ra", tx["amount_vnd"],
            _safe_cell(tx["memo"]), order.get("order_id", ""), order.get("created_at", ""),
            order.get("amount_vnd", ""), _safe_cell(order.get("note", "")),
        ))
    for order_id, order in orders.items():
        if order_id not in matched:
            writer.writerow((
                "Đơn chưa ghép", "", "", "", "", "", order_id, order["created_at"],
                order["amount_vnd"], _safe_cell(order["note"]),
            ))
    return output.getvalue().encode("utf-8-sig")
