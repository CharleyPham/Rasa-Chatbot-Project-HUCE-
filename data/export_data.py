import pyodbc
import pandas as pd

# Cấu hình kết nối của bạn
DB_CONFIG = 'DRIVER={SQL Server};SERVER=CHARLEYPHAM;DATABASE=chatbot;Trusted_Connection=yes;'

try:
    conn = pyodbc.connect(DB_CONFIG)
    query = "SELECT * FROM Laptop"  # Lấy toàn bộ bảng Laptop

    # Đọc dữ liệu vào DataFrame của Pandas
    df = pd.read_sql(query, conn)

    # Xuất ra file CSV (Dùng encoding utf-8-sig để không lỗi tiếng Việt khi mở bằng Excel)
    df.to_csv("laptop_data.csv", index=False, encoding="utf-8-sig")

    print("✅ Xuất file laptop_data.csv thành công!")
    conn.close()
except Exception as e:
    print(f"❌ Lỗi: {e}")