import pyodbc

# Cấu hình của bạn
DB_CONFIG = 'DRIVER={SQL Server};SERVER=CHARLEYPHAM;DATABASE=chatbot;Trusted_Connection=yes;'

def test_connection():
    print("--- ĐANG KIỂM TRA KẾT NỐI SQL SERVER ---")
    try:
        # 1. Thử kết nối
        conn = pyodbc.connect(DB_CONFIG)
        cursor = conn.cursor()
        print("✅ Kết nối thành công!")

        # 2. Kiểm tra phiên bản SQL Server
        cursor.execute("SELECT @@VERSION")
        row = cursor.fetchone()
        print(f"🔹 Phiên bản SQL: {row[0][:50]}...")

        # 3. Kiểm tra xem bảng Laptop có tồn tại không
        cursor.execute("SELECT COUNT(*) FROM Laptop")
        count = cursor.fetchone()[0]
        print(f"✅ Bảng 'Laptop' đã sẵn sàng. Hiện có: {count} dòng dữ liệu.")

        conn.close()
        print("---------------------------------------")
        print("=> Mọi thứ đều HỢP LỆ. Bạn có thể chạy bot ngay!")

    except Exception as e:
        print("❌ KẾT NỐI THẤT BẠI!")
        print(f"Lỗi cụ thể: {e}")
        print("---------------------------------------")
        print("HƯỚNG DẪN SỬA LỖI:")
        print("1. Kiểm tra xem SQL Server (CHARLEYPHAM) đã được bật chưa.")
        print("2. Đảm bảo bạn đã tạo Database tên là 'chatbot'.")
        print("3. Kiểm tra xem bạn đã cài driver chưa (pip install pyodbc).")

if __name__ == "__main__":
    test_connection()