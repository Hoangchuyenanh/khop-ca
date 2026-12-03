# Khớp Ca · Better World

Khớp Ca giúp cửa hàng nhận đơn qua chat ghép từng khoản tiền vào với đơn hàng. Bảng đối soát đưa lời nhắn chuyển khoản và ghi chú đơn lên cùng màn hình. Người bán xác nhận, để chờ hoặc hoàn tác, rồi tải CSV để bàn giao.

Sản phẩm dự thi chủ đề **Trợ lý AI**. Tình huống chính là hai đơn cùng giá, khách đã chuyển khoản nhưng quên ghi mã. E5 xếp hạng hai ghi chú theo nghĩa của lời nhắn tiếng Việt, kể cả khi khách viết không dấu. Người bán có thể để chờ ngay cả khi chỉ còn một đơn cùng tiền.

## Dùng thử

Mở bản chạy dự thi bằng HTTPS, rồi làm theo ba bước sau. [Dùng thử Khớp Ca](https://khop-ca-production.up.railway.app)

1. Chọn **Dùng ca mẫu**. Chọn khoản **T101**, xem gợi ý từ lời nhắn “2 phan khong thit giao cong” và đối chiếu với đơn **A17**.
2. Bấm **Ghép với A17**, rồi **Xuất CSV**. Báo cáo gồm giao dịch đã xử lý, dòng còn chờ và đơn chưa ghép.
3. Chọn **Đổi dữ liệu → Lời nhắn chung chung** để thấy cùng khoản thu được giữ lại cho người bán kiểm tra. Có thể tải hai CSV mẫu và sửa một dòng để kiểm tra thêm.

Ca mẫu là dữ liệu mô phỏng. Ứng dụng đối chiếu hai tệp đã nhập. Xác minh tiền thực nhận vẫn dựa trên hệ thống của bên nhận.

## Chạy từ mã nguồn

Better World quản lý mã nguồn trong kho GitHub riêng tư, với `main` là nhánh mặc định. Kho dành cho tài khoản đã được cấp quyền. Hội đồng chấm có thể dùng ZIP mã nguồn đi kèm hồ sơ. [Kho Khớp Ca](https://github.com/Hoangchuyenanh/khop-ca)

Cần Python 3.13 trên Windows hoặc Linux x86-64, ổ đĩa đủ cho môi trường CPU và tệp trọng số, cùng kết nối tải thư viện và mô hình ở lần cài đặt đầu. Chạy lệnh tại thư mục dự án.

```powershell
uv venv --python 3.13 .venv
uv pip install --link-mode copy --python .venv/Scripts/python.exe -r requirements-dev.txt
.venv/Scripts/python.exe scripts/fetch_model.py
.venv/Scripts/python.exe -m uvicorn khopca.app:create_app --factory --no-access-log
```

Mở [http://127.0.0.1:8000](http://127.0.0.1:8000). Trên Linux, dùng `.venv/bin/python` cho các lệnh trên. Có thể dùng `python -m venv .venv` và `python -m pip install -r requirements-dev.txt` từ môi trường đã kích hoạt. `scripts/fetch_model.py` kiểm SHA-256 của cả chín tệp trong snapshot E5, gồm tokenizer, cấu hình và trọng số safetensors. Sau bước cài đặt, xử lý CSV và suy luận đều chạy trong tiến trình ứng dụng.

### Mẫu CSV

| Tệp | Cột |
|---|---|
| Đơn hàng | `order_id,created_at,amount_vnd,note` |
| Bảng thu | `transaction_id,booked_at,direction,amount_vnd,memo` |

Lưu UTF-8, có thể kèm BOM. Mỗi tệp tối đa 100 dòng dữ liệu và 128 KiB. Ngày giờ theo GMT+7, ví dụ `2026-11-30T11:47:00`. Hai bảng cần thuộc cùng một ca, trong phạm vi 24 giờ. Số VND viết nguyên như `120000`. `direction` nhận `credit` (ghi có) hoặc `debit` (ghi nợ). Ưu tiên mã riêng có cả chữ lẫn số. Với mã chỉ có chữ hoặc dạng số, dùng nhãn rõ trong lời nhắn, ví dụ “mã đơn 002”. Cụm “2 suất” có thể là số lượng.

MVP ghép một khoản ghi có với một đơn cùng số tiền. Chênh tiền, thanh toán tách/gộp, hoàn tiền và khoản ghi nợ cần người bán đối chiếu riêng. Một cặp chỉ được ghi nhận khi người bán xác nhận. Ca có thể xóa ngay từ giao diện, hoặc sẽ hết hạn sau 30 phút không hoạt động. Dùng dữ liệu mô phỏng hoặc dữ liệu đã được phép sử dụng và đã loại thông tin nhận diện khi thử.

## Kiến trúc và đánh giá

- **Giao diện** dùng Jinja2, CSS và JavaScript. **FastAPI** xử lý nhập hai bảng, lưu trạng thái ca và cung cấp báo cáo. **SQLite** gắn dữ liệu với cookie phiên ngẫu nhiên. Ràng buộc duy nhất và giao dịch SQLite bảo vệ cặp đã ghép khi hai tab xác nhận đồng thời.
- Bộ ghép lọc khoản ghi có và số tiền trước, xử lý mã đơn đúng bằng quy tắc. Với lời nhắn thiếu mã, E5 và RapidFuzz xếp hạng các ứng viên. Điểm và khoảng cách giữa các ứng viên được hiệu chỉnh trên tập phát triển. Điểm xếp hạng là chỉ số tương đồng, không phải xác suất. Với lời nhắn chung chung, mã xung đột, điểm sát hoặc hai khoản tranh cùng đơn, sản phẩm để người bán kiểm tra.
- Nếu mô hình gián đoạn, ca đã mở và các quyết định của ca được giữ lại. Ca mới có thể dùng quy tắc mã đơn và chế độ kiểm tra thủ công. `/readyz` trả 503 nếu mô hình chưa sẵn sàng.

Giao diện gửi `X-Khopca-Version` khi thay, xóa hoặc xuất ca. Lấy phiên bản mới nhất từ `GET /matches` hoặc phản hồi sau mỗi thao tác, dùng `new` khi chưa có ca. Mỗi quyết định có hiệu lực đổi phiên bản. Mã 409 yêu cầu xem lại ca trước khi tiếp tục. Hai tab vẫn có thể xử lý các dòng độc lập. Hoàn tác chỉ gỡ cặp mà người bán đã thấy, còn một lần nhấn lặp lại giữ nguyên kết quả.

```powershell
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/python.exe -m evaluation --split evaluation --model-path .model
.venv/Scripts/python.exe -m evaluation --split challenge --model-path .model
.venv/Scripts/python.exe scripts/benchmark_http.py --runs 30
```

Bộ kiểm thử so ba phương án trên cùng dữ liệu mô phỏng. Trong 60 ca đánh giá, E5 + RapidFuzz ghép đúng **16/20** ca thiếu mã, RapidFuzz **3/20**, mã chính xác **0/20**. Toàn tập có **31/33** gợi ý E5 đúng (93,9%), với **2/15** ca mơ hồ vẫn bị gợi ý. Trên 26 ca bổ sung khóa nhãn trước khi chạy, E5 ghép đúng **5/12** ca thiếu mã và vẫn gợi ý ở **1/10** ca mơ hồ. Chưa đạt mục tiêu nội bộ là 95% gợi ý đúng và dừng ở mọi ca mơ hồ. Chưa đo thời gian tiết kiệm tại cửa hàng. [Số đo, hai mốc so sánh và chứng cứ cho từng lỗi](evaluation/results.md).

Kiểm thử giao diện với Edge Windows, sau khi khởi động ứng dụng:

```powershell
$env:KHOPCA_BROWSER_URL = 'http://127.0.0.1:8000'
$env:KHOPCA_BROWSER_CHANNEL = 'msedge'
.venv/Scripts/python.exe -m pytest -q tests/test_browser.py
```

Nếu dùng Chromium do Playwright quản lý, bỏ biến `KHOPCA_BROWSER_CHANNEL` và chạy `python -m playwright install chromium` bằng môi trường dự án.

Kiểm toán ngày 28/11 đã chạy toàn bộ kiểm thử từ bản giải nén trong môi trường Python mới, với Edge và máy chủ E5 thật. Kết quả **74 kiểm thử và 19 kiểm tra con đều qua**. Kiểm tra giao diện ở 320, 390, 768 và 1.366 px bao gồm bảng chứng từ và thao tác bàn phím. Hai ngữ cảnh trình duyệt mở riêng chỉ thấy dữ liệu của phiên tương ứng.

## Đưa lên máy chủ

Dockerfile dành cho Linux x86-64, cài gói CPU đã ghim và thêm trọng số E5 vào image lúc build. Làm thử từ mức 2 vCPU/4 GB, sau đó đo trên máy thật.

```sh
docker build --platform linux/amd64 -t khopca:contest .
docker run -d --name khopca --restart unless-stopped -p 127.0.0.1:8000:8000 \
  -e KHOPCA_SECURE_COOKIE=1 -v khopca-data:/var/lib/khopca khopca:contest
```

Đặt reverse proxy HTTPS phía trước ứng dụng, giữ host của URL công khai, giới hạn tốc độ từ Internet và kiểm tra `/readyz`. Container mặc định lắng nghe cổng 8000. Khi nhà cung cấp đặt `PORT`, máy chủ và healthcheck cùng đọc biến đó. Đặt `KHOPCA_SECURE_COOKIE=1` trên HTTPS và gắn ổ đĩa bền mà người dùng `khopca` có quyền ghi tại `/var/lib/khopca`. Dùng một tiến trình và một bản chạy khi lưu bằng SQLite. Khi thử HTTP trực tiếp ở localhost, bỏ biến cookie bảo mật để trình duyệt gửi lại cookie phiên.

### Kết quả chạy Docker ngày 28/11/2026

Đã dựng image Linux/amd64 trên máy ảo 2 vCPU, cấp 2.432 MiB RAM. Container chạy bằng UID 1000, nhập hai CSV mẫu khi ngắt mạng, dùng E5 đề xuất A17 cho T101 và giữ được cặp đã duyệt sau khi khởi động lại. Tạo lại container với cùng volume vẫn xuất được cặp đó. Đã kiểm tra healthcheck và cổng công bố với `PORT=8129`.

| Tải HTTP qua cổng Docker, 100 đơn cùng tiền | Số yêu cầu đo | Trung vị | p95 |
|---|---:|---:|---:|
| 1 người, 1 khoản thu/lượt | 30 | 429,2 ms | **525,3 ms** |
| 3 phiên gửi đồng thời, 1 khoản thu/lượt | 12 | 881,6 ms | 1.358,7 ms |
| 1 người, 100 khoản thu/lượt | 3 | 1.016,3 ms | 1.041,1 ms |

Mỗi phiên bỏ hai lượt làm nóng. Dòng đầu đạt mục tiêu nội bộ p95 ≤3 giây. Hai dòng sau là phép thử tải ngắn, với ba lượt thì p95 là lượt chậm nhất. Số đo tính từ khi gửi yêu cầu đến khi đọc xong kết quả JSON trên máy ảo. Độ trễ Internet và hạ tầng thi cần đo sau khi triển khai. Chạy lại hai tải bổ sung bằng `scripts/benchmark_http.py --runs 4 --clients 3` và `scripts/benchmark_http.py --runs 3 --credits 100`, dùng `--base-url` để chọn máy chủ.

### Bản chạy trực tuyến

Railway Trial chạy bản dựng từ commit `eeede60` tại Singapore, với một tiến trình FastAPI, E5 CPU và volume SQLite 500 MB tại `/var/lib/khopca`. Serverless đã tắt. Bản chạy được cập nhật bằng thao tác triển khai thủ công. Railway kiểm tra `/readyz` khi khởi động và thử lại tối đa 10 lần nếu tiến trình gặp lỗi. [Ứng dụng](https://khop-ca-production.up.railway.app) · [Trạng thái E5](https://khop-ca-production.up.railway.app/readyz)

Ngày 28/11/2026, đã đọc lại cùng cặp T101 → A17 và báo cáo 9 dòng sau khi Railway khởi động một tiến trình mới. Bộ kiểm thử đạt **74 kiểm thử và 19 kiểm tra con** khi cấu hình Edge chạy qua URL HTTPS. Ngày 03/12/2026, bản chạy được triển khai lại từ commit `eeede60` để thêm hướng dẫn nhanh và làm rõ nhãn trạng thái, mã Python giữ nguyên. Trước khi triển khai, bộ đầy đủ đạt 74 kiểm thử và 19 kiểm tra con trên máy chủ cục bộ. Sau khi triển khai, 10 kiểm thử trình duyệt Edge đạt qua URL HTTPS. Khi nộp bài, giữ nguyên bản chạy đến hết ngày **11/12/2026**, giờ Việt Nam. [Bảng điều khiển Railway](https://railway.com/project/f3cc24b0-2a44-4bf2-ad16-4c8200558ad3)

| Tải qua HTTPS ở Singapore | Số yêu cầu đo | Trung vị | p95 |
|---|---:|---:|---:|
| 100 đơn và 1 khoản thu | 30 | 819,3 ms | **916,9 ms** |
| 3 phiên đồng thời, mỗi phiên 100 đơn và 1 khoản thu | 9 | 1.536,1 ms | 2.433,3 ms |
| 100 đơn và 100 khoản thu | 3 | 1.722,4 ms | 1.868,4 ms |

Bỏ hai lượt làm nóng mỗi phiên. Trial bắt đầu với 5 USD tín dụng và 30 ngày. Ước tính dùng khoảng 4,76 USD tín dụng đến hết 11/12 với RAM 1 GB, CPU trung bình 0,02 vCPU, volume 0,5 GB và tối đa 1 GB lưu lượng ra. Railway báo hóa đơn 0 USD lúc kiểm tra sau triển khai. Theo dõi số dư trong Usage vì Railway có thể dừng dịch vụ khi hết tín dụng. [Chi phí tài nguyên](https://railway.com/pricing) · [Điều kiện Trial](https://docs.railway.com/pricing/free-plan)

Nếu dùng Railway, gắn volume vào `/var/lib/khopca`, đặt `KHOPCA_SECURE_COOKIE=1` và tắt Serverless. Volume mới được Railway gắn với quyền root. Đặt `RAILWAY_RUN_UID=0` và dùng lệnh khởi động dưới đây để bàn giao thư mục cho người dùng `khopca` rồi hạ quyền trước khi chạy FastAPI. [Cách Railway gắn volume](https://docs.railway.com/volumes)

```sh
sh -ec 'install -d -m 0700 -o khopca -g khopca /var/lib/khopca
exec setpriv --reuid=khopca --regid=khopca --init-groups -- uvicorn khopca.app:create_app --factory --host 0.0.0.0 --port "$PORT" --no-access-log'
```

Để kiểm lại một bản trước khi phát hành, mở URL trong hai phiên trình duyệt độc lập. Nhập hai tệp mô phỏng, xác nhận một cặp, tải CSV, khởi động lại dịch vụ rồi kiểm tra cặp đã lưu. Chạy bộ Edge với `KHOPCA_BROWSER_URL` trỏ đến URL HTTPS và đo độ trễ bằng `scripts/benchmark_http.py --base-url <URL HTTPS> --runs 30`.

Repo và ngữ cảnh Docker bỏ qua tệp môi trường, khóa, trọng số đã tải, SQLite cục bộ và CSV ngoài ba tệp demo được liệt kê. Đặt thông tin xác thực triển khai trong công cụ quản lý bí mật của nhà cung cấp. Để đổi dữ liệu demo, kiểm tra lại rằng dữ liệu là mô phỏng trước khi đưa vào Git.

## Chuẩn bị nộp bài

- Chạy `python scripts/package_source.py` để tạo `dist/Khop-Ca-source.zip` và in SHA-256. ZIP có mã ứng dụng, công cụ, dữ liệu mô phỏng, đánh giá, kiểm thử, Dockerfile, lock và README. Các trọng số được tải từ revision đã ghim khi cài. Dữ liệu phiên được lưu riêng ở máy chạy.
- Trưởng nhóm cần xác nhận tư cách đăng ký qua email BTC. Dùng URL HTTPS trên hạ tầng của đội để thử từ mạng ngoài bằng một trình duyệt mới, rồi ghi URL vào hướng dẫn PDF tối đa **một trang A4**. Khớp Ca dùng thử trực tiếp bằng ca mẫu.
- Hồ sơ còn cần **slide PDF tối đa 10 trang** và **MP4 tối đa 3 phút** quay sản phẩm thực chạy. Đội cần kiểm tra bốn tệp trên biểu mẫu và lưu xác nhận nộp trước **23:59:59 ngày 03/12/2026**, giờ Việt Nam. Khóa bản chạy và tệp sau hạn, duy trì URL đến hết **11/12/2026**. [Đề và thành phần bài nộp](https://techday.momo.vn/topic.html) · [Thể lệ chính thức](https://techday.momo.vn/assets/docs/the-le-cuoc-thi.pdf) · [FAQ của BTC](https://techday.momo.vn/#faq)

## Nguồn và khai báo tài sản

| Nguồn | Phạm vi sử dụng |
|---|---|
| [intfloat/multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small/tree/614241f622f53c4eeff9890bdc4f31cfecc418b3), MIT | E5 CPU, revision và thông báo giấy phép theo model card. Kho tải lưu model card cùng trọng số. |
| [Sentence Transformers](https://github.com/huggingface/sentence-transformers), [Transformers](https://github.com/huggingface/transformers), Apache-2.0 | Nạp mô hình cục bộ và chạy suy luận. |
| [PyTorch](https://github.com/pytorch/pytorch), BSD-3-Clause | Phép tính trên CPU. |
| [RapidFuzz](https://github.com/rapidfuzz/RapidFuzz), MIT | Mốc so chữ và một thành phần điểm xếp hạng. |
| [FastAPI](https://github.com/fastapi/fastapi) và [Uvicorn](https://github.com/encode/uvicorn), lần lượt MIT và BSD-3-Clause | API và máy chủ ASGI. |
| [Pydantic](https://github.com/pydantic/pydantic), MIT, [Starlette](https://github.com/Kludex/starlette), BSD-3-Clause | Xác thực dữ liệu API và lớp web của FastAPI. |
| [Jinja2](https://github.com/pallets/jinja), BSD-3-Clause, [python-multipart](https://github.com/Kludex/python-multipart), Apache-2.0 | Render web và đọc hai tệp CSV tải lên. |
| [Playwright](https://github.com/microsoft/playwright-python), Apache-2.0, [pytest](https://github.com/pytest-dev/pytest), MIT, [HTTPX2](https://github.com/pydantic/httpx2), BSD-3-Clause | Công cụ kiểm thử API và giao diện. |
| [axe-core](https://github.com/dequelabs/axe-core), MPL-2.0 | Kiểm tra khả năng tiếp cận trong trình duyệt ở lần kiểm toán, phiên bản 4.14.1. |
| [MoMo Tech Contest](https://techday.momo.vn/topic.html), [thể lệ](https://techday.momo.vn/assets/docs/the-le-cuoc-thi.pdf) | Tài liệu tham chiếu của BTC, truy cập qua các liên kết này khi dùng ZIP mã nguồn. |
| `data/demo/` và `data/benchmark/` | Tình huống tiếng Việt do dự án tự soạn với hỗ trợ AI, dùng để minh họa và đánh giá. Không dùng sao kê hoặc thông tin cá nhân thật. |
| OpenAI Codex và các skill Superpowers | Hỗ trợ lập kế hoạch, viết mã, soạn dữ liệu mô phỏng và kiểm thử. Các chỉ số công bố lấy từ lệnh thực thi. |
| Claude Code (Anthropic) | Ngày 03/12/2026: hỗ trợ rà soát bàn giao, chỉnh giao diện, viết hướng dẫn nhanh trong ứng dụng, soạn hướng dẫn PDF một trang và bộ slide dự thi, chạy kiểm thử và triển khai lại lên Railway. |

Phiên bản thư viện trực tiếp nằm trong `requirements.txt` và `requirements-dev.txt`. `requirements-linux.lock` ghim các gói dùng để dựng container. Giữ thông báo giấy phép của từng tài nguyên khi phân phối kèm.
