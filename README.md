# INT1405 — Hệ thống Phân tán | Bài tập Chương 2 (Lecture 02)

---

## (A) Thông tin hành chính

- **Trường / Khoa**: Khoa Công nghệ Thông tin 2, Học viện Công nghệ Bưu chính Viễn thông - Phân viện Thành phố Hồ Chí Minh (PTITHCM)
- **Môn học phần**: `INT1405` — Hệ thống Phân tán
- **Thông tin sinh viên**:
  - **Mã sinh viên**: `N23DCCN178`
  - **Họ và tên**: Nguyễn Trọng Nhân
  - **Email do trường cung cấp**: `n23dccn178@student.ptithcm.edu.vn` *(cung cấp theo quy định vì tài khoản GitHub tạo repository sử dụng email cá nhân)*
- **Đường dẫn Git Repository**: `https://github.com/nhannguyen2005/Lecture-02`

---

## (B) Thông tin bài tập

### 1. Mô tả bài tập (Chương 2 — Lecture 02)

- **Chủ đề**: `Communication & Naming Lab (RPC / DNS)`
- **Lĩnh vực / Công nghệ**: `Python / C / Linux CLI (dig, BIND)`
- **Yêu cầu đề bài**:
  > Configure a basic RPC client-server stub or test DNS hierarchical zone and record resolution.
- **Sản phẩm yêu cầu**:
  > RPC stub or DNS zone config, query trace output, short verification summary.
- **Tiêu chí đánh giá (Rubric)**:
  - **RPC Stub / DNS Zone Configuration (40%)**: Correctly configured RPC marshaling stub or DNS resource records (`A`, `NS`, `CNAME`).
  - **Resolution & Query Trace Verification (40%)**: Demonstrated iterative/recursive resolution or end-to-end RPC call trace.
  - **Short Lab Summary (20%)**: Concise explanation of naming/communication behavior observed.

---

### 2. Kiến trúc giải pháp & Tóm tắt kết quả (Short Lab Summary)

```mermaid
flowchart LR
    Client["RPC Client Stub\n(rpc_stub.py)"]
    DNS["Hierarchical DNS Resolver\n(dns_resolver.py + zones.json)"]
    Root["Root Zone (.)\nNS ptithcm.edu.vn."]
    TLD["TLD Zone (ptithcm.edu.vn.)\nNS lab.ptithcm.edu.vn."]
    Auth["Auth Zone (lab.ptithcm.edu.vn.)\nCNAME rpc -> calc-01\nA calc-01 -> 127.0.0.1"]
    Server["TCP RPC Skeleton\n(4B Length-Prefixed JSON)"]

    Client -->|"1. Resolve rpc.lab.ptithcm.edu.vn."| DNS
    DNS --> Root --> TLD --> Auth
    Client -->|"2. Framed TCP RPC Call (add, multiply, student_info)"| Server
```

- **DNS Naming (`zones.json`, `dns_resolver.py`)**: Tách biệt tên dịch vụ logic (`api.lab.ptithcm.edu.vn.` → `CNAME` → `rpc.lab.ptithcm.edu.vn.` → `CNAME` → `calc-01.lab.ptithcm.edu.vn.` → `A 127.0.0.1`) khỏi địa chỉ IP máy chủ thông qua ủy quyền phân cấp `NS` (Root `.` → `ptithcm.edu.vn.` → `lab.ptithcm.edu.vn.`). Hỗ trợ cả **Iterative Resolution** (client tự đi từng chặng), **Recursive Resolution** kèm **TTL Cache Hit** giúp bỏ qua toàn bộ chặng phân giải lặp lại, và xử lý `NXDOMAIN` / chống vòng lặp `CNAME`.
- **TCP RPC Stub (`rpc_stub.py`)**: Dùng giao thức đóng khung nhị phân **4-byte big-endian length prefix (`!I`) + JSON marshaling** trên TCP socket, ẩn hoàn toàn chi tiết byte-stream TCP đằng sau lời gọi thủ tục cục bộ (`add`, `multiply`, `student_info`), xử lý rõ lỗi `METHOD_NOT_FOUND` và đo kích thước gói tin + RTT.

---

### 3. Cấu trúc mã nguồn & Dữ liệu mẫu

| Tệp | Mô tả |
|---|---|
| `zones.json` | Dữ liệu cấu hình phân vùng DNS phân cấp (`.`, `ptithcm.edu.vn.`, `lab.ptithcm.edu.vn.`) gồm các bản ghi `NS`, `A`, `CNAME` và `TTL`. |
| `dns_resolver.py` | Bộ phân giải DNS hỗ trợ truy vấn lặp (Iterative), truy vấn đệ quy có cache TTL (Recursive) và xuất trace chi tiết. |
| `rpc_stub.py` | Cài đặt `RPCServer` (skeleton) và `RPCClientStub` (marshaling/unmarshaling qua TCP socket). |
| `main.py` | Chương trình chạy end-to-end: phân giải DNS → gắn địa chỉ IP tìm được cho RPC Server → gọi RPC và in trace. |
| `test_lab.py` | Bộ kiểm thử tự động `unittest` (4 test cases). |
| `screenshots/run-demo.png` | Ảnh chụp màn hình kết quả chạy thực tế. |

---

### 4. Hướng dẫn cài đặt và chạy chương trình

#### Yêu cầu môi trường
- **Python `>= 3.10`** (đã kiểm thử trên **Python 3.13.9**), **không cần cài đặt thư viện bên ngoài**.

#### Các bước thực thi
```bash
# 1. Clone repository
git clone https://github.com/nhannguyen2005/Lecture-02.git
cd Lecture-02

# 2. Chạy chương trình demo (in trace DNS Iterative/Recursive + TCP RPC Stub)
python main.py

# 3. Chạy bộ kiểm thử tự động
python -m unittest discover -v
```

---

### 5. Ảnh chụp màn hình minh chứng chương trình đã chạy

![Lecture 02 Demo & Test Output](screenshots/run-demo.png)

