# ROS 2 and VnRobo Fleet

[Try ROS 2 Humble locally · Thử ROS 2 Humble trên máy](https://github.com/VnRobo/vnrobo-agent/blob/main/TRIAL.md#ros-2-humble)

**This repository's launch file uses a retired API.** Keep Device Tokens out of its launch arguments and YAML files. The current Fleet integration uses the VnRobo Agent example linked above.

**Tệp launch trong kho này dùng API đã ngừng hoạt động.** Đừng nhập Device Token vào lệnh launch hoặc tệp YAML. Để kết nối Fleet, hãy dùng ví dụ VnRobo Agent trong hướng dẫn trên.

## First run

1. On Ubuntu 22.04 with ROS 2 Humble, open a fresh directory in an isolated ROS environment. Follow the **ROS 2 Humble** section to download and verify the kit. No robot or Fleet account is needed.
2. The example sends simulated battery and GPS readings to a local receiver. The first unconfirmed heartbeat is intentional. Look for three tests ending in `OK`.
3. To send real data to Fleet, continue to **Connect a test robot** in the guide. Use a dedicated test robot and the hidden token prompt. The first heartbeat changes its online status and replaces its latest telemetry.

## Chạy lần đầu

1. Trên Ubuntu 22.04 có ROS 2 Humble, mở một thư mục mới trong môi trường ROS tách biệt. Làm theo mục **ROS 2 Humble** để tải và kiểm tra bộ ví dụ. Bạn có thể thử mà không cần robot hay tài khoản Fleet.
2. Ví dụ gửi dữ liệu pin và GPS giả lập tới máy nhận cục bộ. Máy nhận chủ động bỏ qua xác nhận heartbeat đầu tiên. Hãy kiểm tra cả ba bài thử và dòng `OK` cuối cùng.
3. Nếu muốn gửi dữ liệu lên Fleet, làm tiếp mục **Kết nối robot thử nghiệm** trong hướng dẫn. Dùng robot riêng để thử và nhập token tại lời nhắc ẩn. Heartbeat đầu tiên cập nhật trạng thái trực tuyến và thay thế dữ liệu gần nhất của robot đó.

## Development

[Pull request #1](https://github.com/VnRobo/ros2-fleet-bridge/pull/1) tracks the native bridge migration. The local trial above runs independently of this package.

[MIT license](LICENSE)
