"""End-to-end checks against a running Khớp Ca and its real E5 model."""

import csv
import io
import os
import re
from pathlib import Path

import pytest
from playwright.sync_api import expect, sync_playwright

URL = os.getenv("KHOPCA_BROWSER_URL")
pytestmark = pytest.mark.skipif(not URL, reason="Set KHOPCA_BROWSER_URL to test a running server")
DEMO = Path(__file__).resolve().parents[1] / "data" / "demo"


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as playwright:
        channel = os.getenv("KHOPCA_BROWSER_CHANNEL")
        instance = playwright.chromium.launch(channel=channel) if channel else playwright.chromium.launch()
        yield instance
        instance.close()


@pytest.mark.parametrize("viewport", [{"width": 1366, "height": 940}, {"width": 390, "height": 844}])
def test_judge_can_see_evidence_confirm_export_and_try_an_ambiguous_memo(browser, viewport, tmp_path):
    first = browser.new_context(viewport=viewport)
    second = browser.new_context(viewport=viewport)
    try:
        page = first.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(URL)
        expect(page.get_by_role("heading", name="Đối soát khoản thu gọn từng ca.")).to_be_visible()
        with page.expect_response("**/sessions") as sample:
            page.get_by_role("button", name="Dùng ca mẫu").click()
        expect(page.locator("#workspace")).to_be_visible(timeout=20000)
        expect(page.locator("#model-warning")).to_be_hidden()
        expect(page.locator("#evidence-content .badge.suggested")).to_be_visible()
        expect(page.locator("#evidence-content")).to_contain_text("2 phan khong thit giao cong")
        expect(page.locator("#evidence-content")).to_contain_text("Điểm xếp hạng")
        matches = sample.value.json()["matches"]
        for candidate in next(match for match in matches if match["transaction_id"] == "T101")["candidates"]:
            card = page.locator(".candidates .proof").filter(has=page.get_by_text(candidate["order_id"], exact=True))
            expect(card).to_contain_text(f"So chữ {candidate['lexical_score'] * 100:.0f}/100")
            expect(card).to_contain_text(f"E5 {candidate['semantic_score'] * 100:.0f}/100")
        expect(page.locator(".evidence-state")).to_contain_text(re.compile("giờ.*người đến lấy.*Để chờ"))
        page.get_by_role("button", name=re.compile("T102")).click()
        exact_order = page.locator(".candidates .proof")
        expect(exact_order).to_contain_text("Trùng mã đơn")
        expect(exact_order).not_to_contain_text(re.compile("So chữ|E5"))
        page.get_by_role("button", name=re.compile("T101")).click()
        page.get_by_role("button", name="Ghép với A17").click()
        expect(page.locator("#stat-confirmed")).to_have_text("1")

        with page.expect_download() as pending:
            page.get_by_role("button", name="Xuất CSV").click()
        report = tmp_path / "report.csv"
        pending.value.save_as(report)
        records = list(csv.DictReader(io.StringIO(report.read_text(encoding="utf-8-sig"))))
        assert any(r["Mã giao dịch"] == "T101" and r["Mã đơn"] == "A17" and r["Trạng thái"] == "Đã ghép" for r in records)

        page.reload()
        expect(page.locator("#stat-confirmed")).to_have_text("1")
        page.get_by_role("button", name="Hoàn tác").click()
        expect(page.locator("#stat-confirmed")).to_have_text("0")
        isolated = second.new_page()
        isolated.goto(URL)
        expect(isolated.locator("#welcome")).to_be_visible()
        isolated.get_by_role("button", name="Nhập hai CSV").click()
        isolated.locator('[name="orders"]').set_input_files(DEMO / "orders.csv")
        isolated.locator('[name="transactions"]').set_input_files(DEMO / "transactions_ambiguous.csv")
        isolated.get_by_role("button", name="Nhập dữ liệu").click()
        expect(isolated.locator("#evidence-content")).to_contain_text("Cần kiểm tra", timeout=20000)
        expect(isolated.locator("#evidence-content")).to_contain_text("chuyen tien")
        expect(isolated.locator("#evidence-content .badge.suggested")).to_have_count(0)
        assert isolated.locator("#evidence-content .proof-id").all_text_contents()[:3] == ["T101", "A17", "B41"]
        assert isolated.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors
    finally:
        first.close()
        second.close()


def test_manual_picker_exposes_remaining_order_when_same_id_claim_was_handled(browser):
    with browser.new_context() as context:
        page = context.new_page()
        page.goto(URL)
        page.get_by_role("button", name="Nhập hai CSV").click()
        page.locator('[name="orders"]').set_input_files(DEMO / "orders.csv")
        page.locator('[name="transactions"]').set_input_files({
            "name": "two-credits.csv", "mimeType": "text/csv", "buffer": (
                "transaction_id,booked_at,direction,amount_vnd,memo\n"
                "TC01,2026-11-30T11:55:00,credit,120000,don A17\n"
                "TC02,2026-11-30T11:56:00,credit,120000,don A17\n"
            ).encode("utf-8"),
        })
        page.get_by_role("button", name="Nhập dữ liệu").click()
        expect(page.locator("#evidence-content .badge.review")).to_be_visible()
        page.get_by_role("button", name="Ghép với A17").click()
        expect(page.locator("#stat-confirmed")).to_have_text("1")
        page.locator("[data-tx=TC02]").click()
        expect(page.locator("#evidence-content .badge.review")).to_be_visible()
        page.get_by_label("Xem thêm đơn cùng số tiền").select_option("B41", timeout=2000)
        expect(page.get_by_role("button", name="Ghép với B41")).to_be_visible()


def csv_file(name, text):
    return {"name": name, "mimeType": "text/csv", "buffer": text.encode("utf-8")}


def test_export_rechecks_the_shift_open_on_screen(browser, tmp_path):
    with browser.new_context() as context:
        page = context.new_page()
        page.goto(URL)
        page.get_by_role("button", name="Dùng ca mẫu").click()
        page.get_by_role("button", name="Ghép với A17").click()
        expect(page.locator("#stat-confirmed")).to_have_text("1")

        peer = context.new_page()
        peer.goto(URL)
        peer.get_by_role("button", name="Đổi dữ liệu").click()
        peer.get_by_role("button", name="Lời nhắn chung chung").click()
        peer.get_by_role("button", name="Thay dữ liệu").click()
        expect(peer.locator("#workspace-caption")).to_contain_text("chung chung")

        downloads = []
        page.on("download", lambda download: downloads.append(download))
        with page.expect_response("**/export") as response:
            page.get_by_role("button", name="Xuất CSV").click()
        assert response.value.status == 409
        expect(page.locator("#workspace-caption")).to_contain_text("chung chung")
        expect(page.get_by_role("alert")).to_be_focused()
        assert not downloads

        with page.expect_download() as pending:
            page.get_by_role("button", name="Xuất CSV").click()
        report = tmp_path / "reviewed.csv"
        pending.value.save_as(report)
        with report.open(encoding="utf-8-sig", newline="") as source:
            first = next(csv.DictReader(source))
        assert (first["Mã giao dịch"], first["Lời nhắn chuyển khoản"], first["Mã đơn"]) == ("T101", "chuyen tien", "")


@pytest.mark.parametrize("width", [1366, 390])
def test_keyboard_review_moves_to_evidence_and_keeps_focus_when_a_row_leaves_the_filter(browser, width):
    with browser.new_context(viewport={"width": width, "height": 844}) as context:
        page = context.new_page()
        page.goto(URL)
        page.get_by_role("button", name="Dùng ca mẫu").click()
        page.get_by_role("button", name="Cần kiểm tra", exact=True).click()
        page.get_by_role("button", name=re.compile("T103")).press("Enter")
        detail = page.get_by_role("heading", name="Kiểm tra chứng từ")
        expect(detail).to_be_focused(timeout=2000)
        expect(detail).to_be_in_viewport()
        page.keyboard.press("Tab")
        expect(page.get_by_role("button", name="Ghép với E53")).to_be_focused()
        page.keyboard.press("Enter")
        expect(page.locator("#evidence-subtitle")).to_have_text("T104")
        expect(detail).to_be_focused(timeout=2000)

        confirmed = page.get_by_role("button", name="Đã ghép", exact=True)
        confirmed.click()
        page.get_by_role("button", name="Hoàn tác").press("Enter")
        expect(page.locator("#queue-summary")).to_have_text("0 dòng")
        expect(confirmed).to_be_focused()


def test_open_order_in_an_orders_only_shift_has_its_full_original_evidence(browser):
    note = "Để riêng phần ăn cho khách tới nhận sau giờ trưa, giao tại cổng phụ của trường."
    with browser.new_context(viewport={"width": 320, "height": 568}) as context:
        page = context.new_page()
        page.goto(URL)
        page.get_by_role("button", name="Nhập hai CSV").click()
        page.get_by_label("Bảng đơn hàng").set_input_files(csv_file("orders.csv", (
            "order_id,created_at,amount_vnd,note\n"
            "A01,2026-11-30T11:00,40000,Bữa trưa\n"
            f'B02,2026-11-30T11:01,50000,"{note}"\n'
        )))
        page.get_by_label("Bảng thu").set_input_files(csv_file("transactions.csv", (
            "transaction_id,booked_at,direction,amount_vnd,memo\n"
        )))
        page.get_by_role("button", name="Nhập dữ liệu").click()
        expect(page.locator("#queue-content")).to_contain_text("Bảng thu chưa có dòng nào")
        page.get_by_role("button", name=re.compile("Đơn còn mở")).click()
        order = page.get_by_role("button", name=re.compile("B02"))
        expect(order).to_have_count(1)
        order.press("Enter")
        evidence = page.locator("#evidence-content")
        expect(evidence.locator(".proof-id")).to_have_text("B02")
        expect(evidence.locator("q")).to_have_text(note)
        expect(evidence).to_contain_text("50.000 ₫")
        expect(evidence.get_by_role("button", name=re.compile("Ghép với|Để chờ|Hoàn tác"))).to_have_count(0)
        expect(page.locator("#evidence-title")).to_be_focused()


def test_outgoing_money_is_identifiable_in_the_queue_and_in_the_evidence(browser):
    with browser.new_context(viewport={"width": 320, "height": 568}) as context:
        page = context.new_page()
        page.goto(URL)
        page.get_by_role("button", name="Nhập hai CSV").click()
        page.get_by_label("Bảng đơn hàng").set_input_files(DEMO / "orders.csv")
        page.get_by_label("Bảng thu").set_input_files(csv_file("debits.csv", (
            "transaction_id,booked_at,direction,amount_vnd,memo\n"
            "T01,2026-11-30T11:45:00,debit,999999999999,hoàn tiền\n"
        )))
        page.get_by_role("button", name="Nhập dữ liệu").click()
        row = page.get_by_role("button", name=re.compile("T01"))
        expect(row).to_contain_text("Tiền ra")
        expect(row.locator(".row-amount")).to_have_text(re.compile(r"^[−-]999\.999\.999\.999 ₫$"))
        row.click()
        expect(page.locator(".proof-type")).to_have_text("Tiền ra")
        expect(page.locator("#evidence-content").get_by_role("button", name=re.compile("Ghép với"))).to_have_count(0)
        assert page.locator(".proof-amount").evaluate("el => el.scrollWidth <= el.clientWidth")


def test_full_mobile_shift_can_return_to_the_receipt_being_reviewed(browser):
    with browser.new_context(viewport={"width": 320, "height": 568}, has_touch=True,
                             is_mobile=True, locale="vi-VN", timezone_id="Pacific/Honolulu") as context:
        page = context.new_page()
        page.goto(URL)
        page.get_by_role("button", name="Nhập hai CSV").tap()
        orders = "order_id,created_at,amount_vnd,note\n" + "".join(
            f"A{i:02},2026-11-30T11:{i % 60:02},999999999999,Đơn {i}\n" for i in range(100)
        )
        transactions = "transaction_id,booked_at,direction,amount_vnd,memo\n" + "".join(
            f"T{i:02},2026-11-30T11:{i % 60:02},credit,999999999999,don A{i:02}\n" for i in range(100)
        )
        page.get_by_label("Bảng đơn hàng").set_input_files(csv_file("orders.csv", orders))
        page.get_by_label("Bảng thu").set_input_files(csv_file("transactions.csv", transactions))
        page.get_by_role("button", name="Nhập dữ liệu").tap()
        expect(page.locator("#stat-total")).to_have_text("100")
        row = page.get_by_role("button", name=re.compile("T37"))
        row.tap()
        expect(page.locator("#evidence-title")).to_be_in_viewport()
        expect(page.locator(".proof-payment")).to_contain_text("11:37")
        assert page.locator(".proof-amount").evaluate_all("nodes => nodes.every(el => el.scrollWidth <= el.clientWidth)")
        back = page.get_by_role("button", name="Về danh sách")
        expect(back).to_have_count(1)
        back.press("Enter")
        expect(row).to_be_focused()
        expect(row).to_be_in_viewport()
        page.keyboard.press("Tab")
        expect(page.get_by_role("button", name=re.compile("T38"))).to_be_focused()


def test_submitted_csv_stays_open_while_saving_and_can_be_corrected_after_validation(browser):
    with browser.new_context(viewport={"width": 390, "height": 700}) as context:
        page = context.new_page()
        page.goto(URL)
        start = page.get_by_role("button", name="Nhập hai CSV")
        start.press("Enter")
        dialog = page.get_by_role("dialog")
        page.keyboard.press("Escape")
        expect(start).to_be_focused()
        start.press("Enter")
        dialog.get_by_label("Bảng đơn hàng").set_input_files(DEMO / "orders.csv")
        transactions = dialog.get_by_label("Bảng thu")
        transactions.set_input_files(csv_file("bad.csv", (
            "transaction_id,booked_at,direction,amount_vnd,memo\n"
            "T01,2026-11-30T11:45:00,credit,12.000,thanh toan\n"
        )))

        # Hold only delivery of this request so the keyboard can act while the form is saving.
        held = []
        page.route("**/imports", lambda route: held.append(route), times=1)
        with page.expect_request("**/imports"):
            dialog.get_by_role("button", name="Nhập dữ liệu").click()
        busy_cancel = dialog.get_by_role("button", name="Hủy")
        expect(busy_cancel).to_be_disabled(timeout=2000)
        expect(dialog.get_by_role("status")).to_be_visible()
        page.keyboard.press("Escape")
        expect(dialog).to_be_visible()
        held[0].continue_()
        error = dialog.get_by_role("alert")
        expect(error).to_contain_text("số tiền")
        expect(error).to_be_focused()
        expect(error).to_be_in_viewport()
        expect(busy_cancel).to_be_enabled()

        transactions.set_input_files(DEMO / "transactions.csv")
        dialog.get_by_role("button", name="Nhập dữ liệu").click()
        expect(page.locator("#stat-total")).to_have_text("4")
        page.get_by_role("button", name="Xóa ca").click()
        page.keyboard.press("Escape")
        expect(page.locator("#workspace")).to_be_visible()
        page.get_by_role("button", name="Xóa ca").click()
        page.get_by_role("dialog").get_by_role("button", name="Xóa ca").click()
        expect(page.locator("#welcome-title")).to_be_focused()
        page.reload()
        expect(page.locator("#main")).to_have_attribute("aria-busy", "false")
        expect(page.locator("#welcome")).to_be_visible()
