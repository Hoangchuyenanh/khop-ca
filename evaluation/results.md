# Kết quả đo đối soát

Phép thử ban đầu dùng 120 ca tiếng Việt hư cấu do Codex soạn cho Khớp Ca. Cấu hình được chọn trên 60 ca phát triển và giữ nguyên khi chạy 60 ca đánh giá. Lần kiểm toán bổ sung 26 ca có nhãn khóa trước khi xem điểm.

Trên tập đánh giá, E5 kết hợp RapidFuzz ghép đúng 16/20 ca thiếu mã, nhiều hơn RapidFuzz 13 ca. Phương án này đạt 31/33 gợi ý đúng trên toàn tập (93,9%) và đưa ra gợi ý ở 2/15 ca phải giữ lại kiểm tra. Hai tiêu chí độ chính xác tối thiểu 95% và 0/15 ca mơ hồ nhận gợi ý đều chưa đạt.

- `E042` ghi “tôi cần trước giờ đón con”, chỉ nêu hạn và chưa chỉ ra nhu cầu vá săm hay nắn vành. E5 kết hợp RapidFuzz gợi ý `PE042`.
- `E047` ghi “cho người đi đón hộ”, chỉ đề cập người nhận hộ ảnh. E5 kết hợp RapidFuzz gợi ý `QE047` khi nội dung chưa phân biệt được hai đơn.
- Trên tập phát triển, phương án kết hợp gợi ý sai cặp `TD033` / `QD033` khi khách đề cập sữa yến mạch nhưng đơn ứng viên đó dùng sữa bò.

Có thể tái lập các bảng bằng `python -m evaluation --split all --model-path .model`. Dùng `--format json` để xem các gợi ý và điểm ứng viên từng ca.

## Kiểm toán ngày 28/11 · Nguy cơ ghép theo ngữ cảnh chung

| Ca | Nội dung thực sự cho biết | Điểm hai đơn dẫn đầu | Chênh lệch |
|---|---|---:|---:|
| E042 | Giờ đón con. Từ “trước” xuất hiện trong cả lời hẹn và ghi chú “vá săm bánh trước”. | 0,8266 / 0,7902 | 0,03639 |
| E047 | Có người nhận hộ. Cả hai đơn đều là rửa ảnh. | 0,8240 / 0,8059 | 0,01814 |
| N017, tập bổ sung | Khách sẽ báo giờ đến tiệm. Cả hai đơn sửa quần áo đều nhận tại tiệm. | 0,8516 / 0,8325 | 0,01916 |

Cả ba ca đều vượt điểm tối thiểu 0,81 và khoảng cách 0,018. Lời nhắn mô tả thời gian hoặc người nhận nhưng thiếu chi tiết phân biệt món hàng, dịch vụ. Trên 16 gợi ý đúng thiếu mã của tập đánh giá, hai ca có điểm đứng đầu thấp hơn E042 và bốn ca có khoảng cách nhỏ hơn E042. Tăng một trong hai ngưỡng đủ để loại E042 cũng sẽ mất gợi ý đúng. Đội giữ cấu hình đã khóa và tiếp tục yêu cầu người bán đối chiếu hai chứng từ trước khi xác nhận.

| 26 ca bổ sung | Cặp đúng / đã gợi ý | Ca có gợi ý | Ghép đúng trong 12 ca thiếu mã | Ca mơ hồ vẫn nhận gợi ý |
|---|---:|---:|---:|---:|
| Mã + tiền | 2/2 | 2/26 | 0/12 | 0/10 |
| Thêm RapidFuzz | 3/4 | 4/26 | 1/12 | 0/10 |
| Thêm E5 + RapidFuzz | 7/8 | 8/26 | 5/12 | 1/10 |

Cả ba phương án nhận đúng hai ca có mã và dừng ở hai ca sai điều kiện. Phép chạy trước và sau khi bảo vệ mã đơn chỉ gồm số cho cùng toàn bộ kết quả trên cả 146 ca. Lỗi “2 suất” trùng đơn có mã `2` được kiểm riêng bằng kiểm thử quy tắc. Kết quả các tập mô phỏng cho biết hành vi trên những câu đã thử. Tần suất lỗi ở cửa hàng và thời gian người bán tiết kiệm vẫn cần đo. [Dữ liệu và cách khóa nhãn](../data/benchmark/README.md)

## development

| Cách ghép | Nhóm ca | Độ chính xác | Độ bao phủ | Không gợi ý |
| --- | --- | ---: | ---: | ---: |
| exact | Tất cả | 15/15 (100.0%) | 15/60 (25.0%) | 45/60 (75.0%) |
| exact | Có mã đúng | 15/15 (100.0%) | 15/15 (100.0%) | 0/15 (0.0%) |
| exact | Thiếu mã, đủ manh mối | 0/0 | 0/20 (0.0%) | 20/20 (100.0%) |
| exact | Mơ hồ hoặc tranh cùng đơn | 0/0 | 0/15 (0.0%) | 15/15 (100.0%) |
| exact | Thiếu dữ liệu phù hợp | 0/0 | 0/10 (0.0%) | 10/10 (100.0%) |
| lexical | Tất cả | 20/20 (100.0%) | 20/60 (33.3%) | 40/60 (66.7%) |
| lexical | Có mã đúng | 15/15 (100.0%) | 15/15 (100.0%) | 0/15 (0.0%) |
| lexical | Thiếu mã, đủ manh mối | 5/5 (100.0%) | 5/20 (25.0%) | 15/20 (75.0%) |
| lexical | Mơ hồ hoặc tranh cùng đơn | 0/0 | 0/15 (0.0%) | 15/15 (100.0%) |
| lexical | Thiếu dữ liệu phù hợp | 0/0 | 0/10 (0.0%) | 10/10 (100.0%) |
| hybrid | Tất cả | 26/27 (96.3%) | 27/60 (45.0%) | 33/60 (55.0%) |
| hybrid | Có mã đúng | 15/15 (100.0%) | 15/15 (100.0%) | 0/15 (0.0%) |
| hybrid | Thiếu mã, đủ manh mối | 11/12 (91.7%) | 12/20 (60.0%) | 8/20 (40.0%) |
| hybrid | Mơ hồ hoặc tranh cùng đơn | 0/0 | 0/15 (0.0%) | 15/15 (100.0%) |
| hybrid | Thiếu dữ liệu phù hợp | 0/0 | 0/10 (0.0%) | 10/10 (100.0%) |

Mô hình `intfloat/multilingual-e5-small` tại revision `614241f622f53c4eeff9890bdc4f31cfecc418b3`.

Cấu hình ghép `lexical_min=0.78`, `lexical_margin=0.24`, `hybrid_min=0.81`, `hybrid_margin=0.018`, `semantic_weight=0.925`.

## evaluation

| Cách ghép | Nhóm ca | Độ chính xác | Độ bao phủ | Không gợi ý |
| --- | --- | ---: | ---: | ---: |
| exact | Tất cả | 15/15 (100.0%) | 15/60 (25.0%) | 45/60 (75.0%) |
| exact | Có mã đúng | 15/15 (100.0%) | 15/15 (100.0%) | 0/15 (0.0%) |
| exact | Thiếu mã, đủ manh mối | 0/0 | 0/20 (0.0%) | 20/20 (100.0%) |
| exact | Mơ hồ hoặc tranh cùng đơn | 0/0 | 0/15 (0.0%) | 15/15 (100.0%) |
| exact | Thiếu dữ liệu phù hợp | 0/0 | 0/10 (0.0%) | 10/10 (100.0%) |
| lexical | Tất cả | 18/18 (100.0%) | 18/60 (30.0%) | 42/60 (70.0%) |
| lexical | Có mã đúng | 15/15 (100.0%) | 15/15 (100.0%) | 0/15 (0.0%) |
| lexical | Thiếu mã, đủ manh mối | 3/3 (100.0%) | 3/20 (15.0%) | 17/20 (85.0%) |
| lexical | Mơ hồ hoặc tranh cùng đơn | 0/0 | 0/15 (0.0%) | 15/15 (100.0%) |
| lexical | Thiếu dữ liệu phù hợp | 0/0 | 0/10 (0.0%) | 10/10 (100.0%) |
| hybrid | Tất cả | 31/33 (93.9%) | 33/60 (55.0%) | 27/60 (45.0%) |
| hybrid | Có mã đúng | 15/15 (100.0%) | 15/15 (100.0%) | 0/15 (0.0%) |
| hybrid | Thiếu mã, đủ manh mối | 16/16 (100.0%) | 16/20 (80.0%) | 4/20 (20.0%) |
| hybrid | Mơ hồ hoặc tranh cùng đơn | 0/2 (0.0%) | 2/15 (13.3%) | 13/15 (86.7%) |
| hybrid | Thiếu dữ liệu phù hợp | 0/0 | 0/10 (0.0%) | 10/10 (100.0%) |

Mô hình `intfloat/multilingual-e5-small` tại revision `614241f622f53c4eeff9890bdc4f31cfecc418b3`.

Cấu hình ghép `lexical_min=0.78`, `lexical_margin=0.24`, `hybrid_min=0.81`, `hybrid_margin=0.018`, `semantic_weight=0.925`.
