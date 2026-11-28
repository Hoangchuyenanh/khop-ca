# Tiến độ Khớp Ca

## 28/11/2026 · MVP tích hợp và đánh giá lần đầu

- Kế hoạch đã duyệt nằm tại [docs/superpowers/plans/2026-11-27-better-world.md](docs/superpowers/plans/2026-11-27-better-world.md). Đang làm việc ở nhánh `codex/khop-ca` trong thư mục dự án MoMo.
- Đã tích hợp giao diện tiếng Việt, nhập hai CSV, bộ ghép E5 CPU và RapidFuzz, chứng cứ, xác nhận thủ công, phát hiện ca mơ hồ, hoàn tác, xuất CSV và xóa ca. Có ba tệp demo và hai tập đánh giá mô phỏng.
- Trọng số E5 cục bộ đã kiểm SHA-256. Sau khi sửa bộ kiểm thử giao diện bám nhãn thay đổi, checkpoint gần nhất đạt **45 test và 10 subtest** với ứng dụng Uvicorn, SQLite và mô hình thật trên Edge desktop/mobile.
- Tập đánh giá 60 ca cho E5 + RapidFuzz ghép đúng 16/20 ca thiếu mã, RapidFuzz ghép đúng 3/20. Tổng 31/33 gợi ý đúng, hai trong 15 ca mơ hồ vẫn hiện gợi ý. Giữ ngưỡng đã khóa trên tập phát triển. [Báo cáo](evaluation/results.md)
- Phép đo HTTP sơ bộ sau khi nạp mô hình đạt p95 1.399,8 ms với 100 đơn và một khoản thu, 30 lượt trên máy phát triển Windows. Đo lại sau khi sửa ở mốc cuối.
- Rà soát phát hiện ba việc còn lại. Hoàn tác ở tab cũ có thể xóa kết quả ghép mới. Nhập CSV đang chờ mô hình có thể tạo lại ca vừa xóa ở tab khác. Bộ chọn thủ công có thể bỏ sót đơn cùng tiền khi gợi ý ban đầu đã được dùng. Cần chạy lại browser, xác nhận lock Linux và cập nhật hướng dẫn.
- Chưa có URL HTTPS dự thi hoặc kết quả đo với người bán. Máy phát triển chưa có Docker để chạy thử image Linux.

## 28/11/2026 · Sửa thao tác qua nhiều tab và chuẩn bị gói Linux

- Tái hiện ba lỗi API bằng kiểm thử và lỗi bộ chọn bằng Edge. Nhập lại và xóa ca giờ so phiên bản ca trong cùng giao dịch SQLite. Hoàn tác kiểm tra cặp ghép mà tab từng hiển thị, nên tab cũ không xóa được một cặp mới.
- Bộ chọn thủ công hiển thị mọi đơn cùng tiền chưa ghép còn thiếu trong hai thẻ chứng cứ. Kiểm thử giao diện mới dựng tình huống hai khoản cùng tham chiếu A17 và kiểm tra B41 sau khi người dùng xử lý khoản đầu.
- Sau thay đổi, **46 kiểm thử API, bộ ghép và đánh giá, cùng 10 subtest**, đều qua. Đã kiểm cú pháp JavaScript. Chờ chạy lại cả ba luồng Edge với bản máy chủ mới.
- Lock Linux x86-64 đã phân giải thành công cả 47 gói bằng `uv pip install --dry-run`. Wheel PyTorch CPU dùng URL chính thức có SHA-256; Dockerfile cài từ lock.

## 28/11/2026 · Xác minh bản MVP cuối

- **49 test và 10 subtest đều qua**, bao gồm ba luồng Playwright với Edge trên máy chủ thật, E5 đã nạp và SQLite. Luồng kiểm tra gồm ca mẫu desktop/mobile, nhập CSV mơ hồ, xuất và đọc lại báo cáo, hoàn tác, cách ly phiên và chọn đơn còn mở sau khi xử lý khoản cạnh tranh.
- Chạy lại đánh giá bằng mô hình thật và thu đúng kết quả của [báo cáo](evaluation/results.md). E5 + RapidFuzz gợi ý đúng 31/33 trên 60 ca mô phỏng và có hai gợi ý sai trong 15 ca đáng ra cần kiểm tra.
- Đo 30 lượt HTTP sau hai lượt làm nóng trên máy Windows Intel Core i5-13500H. Mỗi lượt nhập một khoản thu và 100 đơn cùng số tiền, chạy suy luận E5 thật. Trung vị **1.327,8 ms**, p95 **1.405,4 ms**. Số đo chưa bao gồm độ trễ kết nối Internet hoặc máy dựng từ Docker.
- Máy chủ kiểm thử đang ở `http://127.0.0.1:8000`, `/readyz` xác nhận E5 sẵn sàng. Khi khôi phục phiên làm việc, lệnh chạy ở [README](README.md). `.venv/`, `.model/` và SQLite trong `var/` là tệp cục bộ bị Git bỏ qua. Hai PDF gốc vẫn trong thư mục dự án.
- Việc còn lại trước khi nộp cuộc thi là chọn máy chủ được phép sử dụng, dựng image và xác minh URL HTTPS từ mạng ngoài, thử với người bán, rồi đóng gói bốn thành phần theo thể lệ. Chưa có kết quả ở các bước này.

## 28/11/2026 · Kiểm toán trước nộp, mốc API

- Đã đọc lại hai PDF trong dự án, kế hoạch đội đã duyệt, đề và FAQ trực tuyến. PDF thể lệ hiện hành khớp từng byte với bản lưu. Bài thi cần URL hoạt động độc lập với máy đội và bốn thành phần quy định.
- Tái hiện ba lỗi bằng kiểm thử trước khi sửa. Tab cũ có thể ghi đè quyết định khi thay dữ liệu, có thể tải báo cáo khác với ca trên màn hình, và lần nhập chỉ dùng quy tắc có thể báo E5 đã hồi phục. Phiên bản ca giờ đổi sau từng quyết định có hiệu lực. Bản xuất có thể yêu cầu đúng phiên bản. Kiểm tra tình trạng mô hình thử suy luận lại khi E5 gián đoạn.
- Chạy `python -m pytest -q tests/test_app.py` đạt **22/22** sau sửa. Đang kiểm chứng giao diện thật, tập AI bổ sung, Docker và hiệu năng.

## 28/11/2026 · Mốc kiểm toán AI và dữ liệu

- Khóa nhãn 26 ca bổ sung trước khi đọc điểm của mô hình. Chạy cả ba phương án bằng E5 cục bộ trên 60 ca phát triển, 60 ca đánh giá và 26 ca bổ sung. Tệp JSON kết quả trước và sau sửa quy tắc mã số cho kết quả giống nhau ở từng ứng viên. Trên 26 ca mới, E5 đúng 7/8 gợi ý, đúng 5/12 ca thiếu mã và vẫn gợi ý ở 1/10 ca mơ hồ. RapidFuzz đúng 3/4 gợi ý và 1/12 ca thiếu mã. [Phân tích lỗi và số đo](evaluation/results.md)
- Đã sửa trường hợp số lượng hoặc số tiền bị nhận là mã đơn chỉ gồm số. “Mã đơn 002” vẫn là bằng chứng hợp lệ. Hai lỗi E042 và E047 của tập đánh giá và lỗi N017 của tập mới vẫn được công bố. Chỉ số tốt/xấu chồng lấn. Đội giữ nguyên toàn bộ ngưỡng, tiếp tục yêu cầu xác nhận thủ công.
- Đã kiểm mốc 100 dòng, 128 KiB, tiếng Việt có BOM, thứ tự cột, ghi chú nhiều dòng, giờ qua nửa đêm, số tiền và dữ liệu lỗi. Đã sửa công cụ tải E5 để phát hiện tokenizer hoặc cấu hình hỏng, rồi xác thực cả chín tệp của mô hình cục bộ. Máy ảo Linux tạm đã khởi động Docker và đang dựng thật.

## 28/11/2026 · Mốc trình duyệt và container

- Edge thật đã kiểm tra ca mẫu, tải CSV, báo lỗi và sửa tệp, xem đơn còn mở, khoản ghi nợ, chọn thủ công, để chờ, hoàn tác, xóa ca và tải báo cáo. Đã sửa trường hợp xuất nhầm ca ở tab cũ, mất tiêu điểm sau thao tác và khó quay lại dòng đang xử lý trên điện thoại. Mỗi thẻ gợi ý hiện điểm so chữ và E5 vừa tính, kèm hướng dẫn để chờ khi giờ hẹn hay người lấy hộ là chi tiết duy nhất.
- Docker Engine 29.9.3 trên máy ảo Linux/amd64 đã dựng được image. Lần kiểm đầu container chạy bằng UID 1000, tắt mạng vẫn nhập được 6 đơn và 4 giao dịch, E5 gợi ý đúng A17 cho T101. Sau restart, CSV còn cặp đã duyệt và healthcheck báo healthy.
- Đã thêm gói nguồn tái lập do `scripts/package_source.py` tạo. Bước kế tiếp là kiểm thử trên môi trường mới cài từ ZIP, xác minh volume qua tạo lại container, đo qua cổng đã công bố và ghi SHA-256 cuối cùng.

## 28/11/2026 · Mốc Docker và hiệu năng trên bản cuối

- Docker Engine 29.9.3, Linux/amd64, hai vCPU, 2.432 MiB RAM. ID image đã chạy cục bộ là `sha256:8a0bac2b083b21baf68f6e5218e7c83894dc87d97290429e80fa796925068a8e`. Cổng tùy chỉnh, cookie Secure/HttpOnly, E5 offline, UID 1000, healthcheck, restart và dựng lại container dùng cùng volume đều đã kiểm tra. Báo cáo sau mỗi lần khởi động có 9 dòng dữ liệu và giữ đúng T101 → A17. Dữ liệu thử chỉ nằm ở máy cục bộ.
- Qua cổng Docker, với 100 đơn và 1 khoản thu, 30 lần nhập cho trung vị 429,2 ms và p95 525,3 ms. Ba phiên đồng thời, bốn lượt mỗi phiên, cho p95 1.358,7 ms. Ba lượt nhập đủ 100 đơn × 100 khoản cho p95 1.041,1 ms. Mỗi phiên bỏ hai lượt đầu. `docker stats` ghi 596,7 MiB tại một lần quan sát sau restart. Chưa đo bộ nhớ đỉnh hay độ trễ qua Internet.
- Máy Windows cài bản giải nén ban đầu vướng lỗi hardlink 396 của thư mục đồng bộ. Đã sửa lệnh README sang `uv pip install --link-mode copy`, cài được và `uv pip check` xác nhận đủ 56 gói tương thích.

## 28/11/2026 · Kết luận kiểm toán trước nộp

- **Bản ZIP đã kiểm** là [dist/Khop-Ca-source.zip](dist/Khop-Ca-source.zip), 34 tệp, 79.661 byte, SHA-256 `eb1fdcde5820dd6fa6009f8771ee0613588a2543cb207f392662a4072189dd34`. Đã so từng tệp với mã nguồn, kiểm CRC, so toàn bộ đầu vào sản phẩm trong lần dựng Docker và đóng gói lại từ bản giải nén. Hai ZIP giống từng byte. [Cách chạy và dựng lại](README.md)
- Từ bản giải nén, dùng môi trường Python 3.13 mới, trọng số E5 cục bộ đã kiểm SHA và Edge 158.0.4370.45. Chạy lại toàn bộ `python -m pytest -q` với `KHOPCA_BROWSER_URL` trỏ đến ứng dụng thật và `KHOPCA_BROWSER_CHANNEL=msedge`. **74 kiểm thử và 19 kiểm tra con đều qua**, không bỏ qua luồng trình duyệt. Chạy lại `python -m evaluation --split all --format json --model-path <thư mục E5>` trong môi trường mới cho cùng mọi điểm, cặp dự đoán và chỉ số trên 146 ca.
- So giao diện ở 320, 390, 768 và 1.366 px. Trang đầu và bảng đối soát không tràn ngang. axe-core không báo vi phạm trong tám trạng thái này và yêu cầu tự kiểm tương phản trên nền chuyển màu ở trang đầu. Đã đo màu nền ngay sau các nét chữ trong phần đó trên ảnh Edge. Tỷ lệ thấp nhất là 5,33:1. Phép kiểm này chỉ bao phủ các màn hình và độ rộng đã thử.
- Đã tắt máy ảo kiểm toán. Bản trong thư mục dự án đang phục vụ tại `http://127.0.0.1:8000` trên máy này. Kiểm tra cuối xác nhận `/readyz` trả 200, T101 → A17 xuất đúng trong báo cáo, sau đó đã xóa riêng phiên dữ liệu thử.

| Tiêu chí chấm | Bằng chứng hiện có | Điểm đội cần giải trình |
|---|---|---|
| Sáng tạo | Hai đơn cùng giá, một lời nhắn không dấu, có xếp hạng ngữ nghĩa, chứng từ gốc và quyền từ chối | Giá trị tập trung ở đơn thiếu mã nhưng còn manh mối. Khi mã rõ ràng, quy tắc đã đủ. |
| Chất lượng và hoàn thiện | Đã chạy trọn luồng trên trình duyệt, cài từ ZIP, chạy Docker, thử mất mô hình, tải đồng thời, giữ dữ liệu qua restart | Chưa có URL HTTPS được thử từ mạng ngoài. Cần kiểm cấu hình proxy, lưu trữ và khả năng truy cập đúng bản phát hành. |
| Tiềm năng tác động | Trên tập đánh giá, E5 ghép đúng 16/20 ca thiếu mã, RapidFuzz đúng 3/20 | Chưa có phép đo với người bán. Tỷ lệ gợi ý sai ở cửa hàng và số phút tiết kiệm vẫn chưa biết. |

**Việc còn lại theo thứ tự nộp**

1. **C, trưởng nhóm** xác nhận Better World đã đăng ký hợp lệ bằng phản hồi BTC. Trong dự án chưa có bằng chứng xác nhận của đội.
2. **B** triển khai bản đã kiểm lên máy chủ đội được phép dùng, gắn volume và HTTPS. Mở URL từ mạng ngoài, kiểm lại ca mẫu, hai CSV, xác nhận và xuất. Ghim bản phát hành, duy trì đến hết 11/12.
3. **C phối hợp A/B** hoàn thành hướng dẫn PDF tối đa một trang A4 có URL thật, bộ slide PDF tối đa 10 trang và MP4 quay sản phẩm chạy tối đa 3 phút. Tại mốc này có ZIP, còn thiếu ba hiện vật trên. Trưởng nhóm nộp cả bốn qua nền tảng trước **23:59:59 ngày 03/12/2026**, giờ Việt Nam, lưu xác nhận và giữ nguyên bản đã nộp sau hạn. [Đề thi](https://techday.momo.vn/topic.html) · [Thể lệ](https://techday.momo.vn/assets/docs/the-le-cuoc-thi.pdf) · [FAQ](https://techday.momo.vn/#faq)
4. **A/C** thực hiện phép thử trong kế hoạch với ba người từng thu tiền, hai bộ tám ca, đảo thứ tự dùng bảng tính và ứng dụng. Ghi thời gian, ghép sai và ca còn treo trước khi đưa ra tuyên bố tác động. Đây là mục tiêu nội bộ để củng cố bài trình bày.

## 28/11/2026 · Chuẩn bị GitHub và hạ tầng dự thi

- Checkout gốc ở nhánh `codex/khop-ca`, ban đầu chưa có commit và chưa có remote. Plugin GitHub và GitHub CLI xác nhận cùng tài khoản `Hoangchuyenanh`. Kiểm tra cả hai không tìm thấy `Hoangchuyenanh/khop-ca`. Chờ duyệt trước khi tạo tài nguyên bên ngoài.
- Đã bổ sung quy tắc loại tệp xác thực, cơ sở dữ liệu cục bộ và CSV ngoài ba tệp demo cho Git và Docker. Giữ UTF-8/LF để checksum của tập thử và gói mã nguồn tái lập trên Windows lẫn Linux. Sau thay đổi, bộ kiểm thử trên ứng dụng cục bộ với Edge đạt **74 kiểm thử và 19 kiểm tra con**.
- Ưu tiên Railway Trial nếu tài khoản đủ điều kiện, dung lượng và thời hạn tín dụng đáp ứng đến hết 11/12. Gói Trial có 1 GB RAM, ổ đĩa, Docker, HTTPS và tín dụng 5 USD tối đa 30 ngày. Railway Free vẫn chỉ có 0,5 GB RAM và tự ngủ. Render Free tự ngủ và thiếu ổ bền cho SQLite. Chưa tìm thấy Better World trong danh sách cấp tài nguyên AWS công khai. Nếu cần phương án trả phí, xin đội duyệt giá trước. [Railway Trial](https://docs.railway.com/pricing/free-trial) · [Railway Free](https://docs.railway.com/pricing/free-plan) · [Render Free](https://render.com/docs/free) · [Danh sách tài nguyên MoMo](https://techday.momo.vn/assets/docs/danh-sach-doi-nhan-tai-nguyen.html)
- Quét mã sắp đưa lên GitHub bằng Gitleaks. Ba kết quả là SHA-256 của tokenizer và cấu hình, đối chiếu khớp với snapshot E5 đã ghim. Phép quét sau khi đối chiếu ba dòng này báo không có bí mật.
- Dựng Docker lại với quy tắc bỏ qua mới. Hai tệp kiểm tra giả lập, một tệp môi trường và một SQLite, đã bị loại khỏi image. Xác nhận chạy UID 1000 trên volume khởi đầu do root sở hữu. Trên máy ảo giới hạn 1 vCPU và 1 GB, 30 lần nhập 100 đơn với một khoản thu đạt p95 **1.180,8 ms**. Tải ngắn 100 đơn × 100 khoản và 3 phiên đồng thời qua, nhưng cgroup từng chạm trần bộ nhớ. Đây là số đo cục bộ, cần xem RAM và tín dụng trên dịch vụ thật trước khi chốt.

## 28/11/2026 · Tích hợp GitHub

- Sau khi được duyệt, tạo kho riêng tư `Hoangchuyenanh/khop-ca` và đẩy commit nền `369debe` lên `main`. GitHub xác nhận kho riêng tư và SHA trên máy chủ trùng checkout. Nhánh hiện có `codex/khop-ca` theo dõi `origin/main` trong cùng thư mục dự án. [Kho Khớp Ca](https://github.com/Hoangchuyenanh/khop-ca)
- Bước Railway đang chờ chủ tài khoản xác thực CLI. Chỉ triển khai nếu workspace đang ở Trial, tín dụng còn đủ đến hết ngày 11/12 và có thể chạy với chi phí thực trả 0 USD.

## 28/11/2026 · Railway Trial và cấu hình sản xuất

- Sau khi chủ tài khoản cấp quyền CLI, Railway API xác nhận Trial còn **30 ngày, 5 USD tín dụng, 0 USD đã dùng** và chưa gắn phương thức thanh toán.
- Ước tính khoảng **4,76 USD tín dụng** tới 00:00 ngày 12/12 giờ Việt Nam nếu RAM dùng liên tục đủ 1 GB, CPU trung bình 0,02 vCPU, volume đủ 0,5 GB và lưu lượng ra 1 GB. Tải thực tế quyết định mức trừ tín dụng. [Đơn giá Railway](https://railway.com/pricing) · [Điều kiện Trial](https://docs.railway.com/pricing/free-plan)
- Đã cấu hình một replica ở Singapore, giới hạn 1 vCPU và 1 GB RAM, tắt Serverless, thử lại tối đa 10 lần khi tiến trình lỗi và dùng `/readyz` để chờ E5 sẵn sàng. Volume 500 MB tại `/var/lib/khopca` đã báo `READY`.
- Railway dựng Docker thành công từ 15 tệp cần thiết lấy từ commit `61af1df`. Khi dựng, công cụ tải đã kiểm SHA-256 snapshot E5. Dịch vụ dùng bản tải thủ công từ commit đã chọn. [Bảng điều khiển Railway](https://railway.com/project/f3cc24b0-2a44-4bf2-ad16-4c8200558ad3)

## 28/11/2026 · HTTPS và lưu trữ trên Railway

- URL công khai trả `HTTP 200` ở `/readyz`. Qua HTTPS, đã nhập hai CSV, xác nhận E5 gợi ý A17 cho T101, duyệt và đọc lại báo cáo 9 dòng. Cookie phiên có Secure, HttpOnly và SameSite=Lax. [Ứng dụng](https://khop-ca-production.up.railway.app) · [Trạng thái E5](https://khop-ca-production.up.railway.app/readyz)
- Railway ghi nhận tiến trình mới hoàn thành khởi động lúc 12:22:46, giờ Việt Nam. Dùng lại phiên thử sau lần restart, đọc được cặp T101 → A17 và báo cáo 9 dòng rồi xóa phiên thử. Chạy lại bộ kiểm thử với Edge và URL HTTPS đạt **74 kiểm thử và 19 kiểm tra con**.
- Đo qua HTTPS sau làm nóng, p95 **916,9 ms** cho 30 lượt 100 đơn và một khoản thu, **2.433,3 ms** cho 9 lượt gửi từ ba phiên đồng thời, **1.868,4 ms** qua ba lượt 100 đơn và 100 khoản. Railway ghi nhận mẫu RAM cao nhất khoảng 707 MB trong khoảng kiểm thử. Đây là giá trị lấy mẫu, chưa phải đỉnh tuyệt đối.
- Lần kiểm cuối, deployment báo `SUCCESS`, một replica ở Singapore, Serverless tắt và volume vẫn gắn đúng. Đã kiểm DNS công khai, TLS 1.3 và chứng chỉ có hạn qua ngày 11/12. Railway API báo Trial còn 30 ngày, 5 USD tín dụng theo số dư hiển thị, hóa đơn 0 USD và chưa có phương thức thanh toán. Số dư có thể cập nhật trễ hơn số liệu sử dụng.
- Bản chạy đã được chuẩn bị để giữ đến hết 11/12, tùy số dư thực tế. Giữ nguyên bản thủ công khi nộp và theo dõi mục Usage của Railway. Bài thi chưa được nộp.
