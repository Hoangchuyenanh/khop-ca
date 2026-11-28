# Bộ ca đối soát mô phỏng của Khớp Ca

Codex soạn các cửa hàng hư cấu, ghi chú đơn, lời nhắn chuyển khoản và nhãn tiếng Việt cho dự án. Giám khảo có thể mở từng tệp, xem nhãn và chạy lại phép so sánh bằng mã nguồn đi kèm. Đây là phép thử nội bộ trên dữ liệu mô phỏng.

| Tệp | Mục đích | Số ca |
| --- | --- | ---: |
| `development.jsonl` | Hiệu chỉnh ngưỡng và trọng số | 60 |
| `evaluation.jsonl` | Đánh giá sau khi khóa cấu hình | 60 |
| `challenge.jsonl` | Kiểm tra bổ sung trên các nhãn mới | 26 |

Mỗi tập 60 ca gồm 15 ca có mã hợp lệ, 20 ca thiếu mã nhưng có đủ manh mối, 15 ca mơ hồ hoặc tranh cùng đơn và 10 ca thiếu bản ghi hoặc có khoản thu không hợp lệ. Hai tập dùng các cửa hàng và họ tình huống riêng. Ba CSV trong `data/demo/` là ca trình diễn riêng.

Mỗi dòng JSON là dữ liệu của một ca bán độc lập. `orders` và `transactions` dùng các trường tương ứng với hai CSV của ứng dụng. Số tiền là số nguyên VND, giờ là ISO 8601 theo UTC+7. Mỗi nhãn trong `expected_pairs` có thứ tự `[transaction_id, order_id]`. Mảng rỗng yêu cầu ứng dụng giữ ca để kiểm tra hoặc đánh dấu chưa có bản ghi phù hợp. Nhãn được gán khi soạn tình huống, trước khi tính điểm E5 hoặc RapidFuzz.

## Chạy và đọc kết quả

Trong lần kiểm toán ngày 28/11, một lượt soạn riêng của Codex tạo `challenge.jsonl` trước khi xem điểm mô hình, văn bản của các ca đánh giá cũ hay kết quả xếp hạng. Tập này có 26 ca gồm 12 ca thiếu mã có manh mối, 10 ca mơ hồ, hai ca đúng mã và hai ca sai điều kiện. Tên cửa hàng, họ tình huống và lời nhắn không trùng hai tập cũ. SHA-256 của tệp đã khóa là `882605ab206e9645bc714eb04baada853d79a703410b7b89de53f31000598ae2`. Có thể chạy riêng bằng `python -m evaluation --split challenge --model-path .model`. Cả ba tập đều do AI hỗ trợ soạn và còn cần người bán rà nhãn.

[Kết quả đã đo trên hai tập](../../evaluation/results.md)

```sh
python -m evaluation --split evaluation --model-path .model
python -m evaluation --split all --format json --model-path .model
python -m evaluation --split evaluation --methods exact lexical
```

Bỏ `--model-path` để dùng snapshot E5 được ghim revision qua Hugging Face. So mã (`exact`), so chữ RapidFuzz (`lexical`) và E5 kết hợp RapidFuzz (`hybrid`) đều đi qua bộ ghép của ứng dụng với cùng đơn, giao dịch và bộ lọc. JSON ghi cặp được gợi ý, nhãn, trạng thái từng khoản và điểm ứng viên để kiểm tra.

- Độ chính xác là số cặp đúng chia cho tổng số cặp được gợi ý.
- Độ bao phủ là số ca có ít nhất một gợi ý chia cho tổng số ca. Một ca vẫn được tính vào độ bao phủ nếu gợi ý sai.
- Tỷ lệ dừng là số ca không có gợi ý chia cho tổng số ca. Khi mẫu số bằng 0, JSON ghi `null` và bảng Markdown chỉ hiển thị tử số và mẫu số.

## Hiệu chỉnh trên 60 ca phát triển

Chọn cấu hình có độ chính xác tổng thể từ 95% và không gợi ý ở mọi ca nhãn mơ hồ. Ưu tiên số ca thiếu mã ghép đúng, sau đó ít cặp sai hơn và sau cùng là tổng khoảng cách tuyệt đối nhỏ nhất so với cấu hình ban đầu.

Với RapidFuzz, dò điểm tối thiểu từ 0,68 đến 1,00 cách 0,02 và chênh lệch tối thiểu từ 0,06 đến 0,30 cách 0,02. Với E5 kết hợp RapidFuzz, vòng đầu dò điểm tối thiểu từ 0,60 đến 0,90 cách 0,02, chênh lệch `0.02, 0.03, 0.04, 0.05, 0.06, 0.08, 0.10` và trọng số E5 từ 0,70 đến 1,00 cách 0,05. Vòng sau dò điểm từ 0,790 đến 0,850 cách 0,005, chênh lệch từ 0,010 đến 0,030 cách 0,002 và trọng số E5 từ 0,875 đến 1,000 cách 0,005.

Cấu hình ban đầu của RapidFuzz là điểm 0,78 và chênh lệch 0,10. Cấu hình ban đầu của E5 kết hợp là điểm 0,70, chênh lệch 0,04 và trọng số E5 là 0,80. Sau hai vòng, khóa RapidFuzz ở điểm 0,78 và chênh lệch 0,24, đồng thời khóa E5 kết hợp ở điểm 0,81, chênh lệch 0,018 và trọng số E5 là 0,925.
