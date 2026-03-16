from typing import Any, Text, Dict, List
from rasa_sdk.events import AllSlotsReset, SlotSet
from rasa_sdk import Action, Tracker
from rasa_sdk.executor import CollectingDispatcher
import pyodbc
import random
import re

# Cấu hình kết nối SQL Server
DB_CONFIG = 'DRIVER={SQL Server};SERVER=CHARLEYPHAM;DATABASE=chatbot;Trusted_Connection=yes;'


def parse_smart_budget(budget_str: str):
    """Chuyển đổi từ lóng và trích xuất khoảng giá (Min, Max)"""
    if not budget_str:
        return 0.0, 100000000.0  # Mặc định 0 đến 100 triệu

    text = str(budget_str).lower()
    # Tìm tất cả các con số trong câu
    numbers = re.findall(r'\d+(?:\.\d+)?', text)

    if not numbers:
        return 0.0, 100000000.0

    # Hàm phụ đổi số sang tiền VNĐ
    def convert_to_vnd(val_str):
        val = float(val_str)
        if any(word in text for word in ["củ", "triệu", "tr", "chẹo"]):
            return val * 1000000
        elif any(word in text for word in ["k", "nghìn", "ngàn"]):
            return val * 1000000 if val < 1000 else val * 1000
        return val * 1000000 if val < 1000 else val

    parsed_numbers = [convert_to_vnd(n) for n in numbers]

    # Phân loại 1 số hay 2 số
    if len(parsed_numbers) == 1:
        # Nếu khách gõ "20 triệu" -> Tìm từ 0 đến 20 triệu
        return 0.0, parsed_numbers[0]
    else:
        # Nếu khách gõ "từ 10 đến 20 triệu" -> Lấy số nhỏ làm Min, số lớn làm Max
        return min(parsed_numbers[0], parsed_numbers[1]), max(parsed_numbers[0], parsed_numbers[1])


class ActionLaptopRecommend(Action):
    def name(self) -> Text:
        return "action_laptop_recommend"

    def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any]
    ) -> List[Dict[Text, Any]]:

        # 1. Lấy dữ liệu từ các Slot
        use_slot = tracker.get_slot("laptop_use")
        budget_slot = tracker.get_slot("laptop_budget")
        ram_slot = tracker.get_slot("ram")
        screen_slot = tracker.get_slot("screen_size")
        brand_slot = tracker.get_slot("query_brand")

        # 2. Kiểm tra ngân sách bắt buộc
        if not budget_slot:
            dispatcher.utter_message(text="Dạ ngân sách của bác khoảng bao nhiêu để em lọc máy chuẩn nhất ạ?")
            return []

        # 3. Xử lý logic tìm kiếm
        min_budget, max_budget = parse_smart_budget(budget_slot)

        mapping = {
            "Gaming": ["game", "chơi game", "chơi", "giải trí", "gaming", "fps", "đồ họa nặng", "card rời mạnh"],
            "Notebook": ["học", "học tập", "văn phòng", "cơ bản", "notebook"],
            "Workstation": ["đồ họa", "thiết kế", "kỹ thuật", "code"],
            "Ultrabook": ["mỏng", "nhẹ", "doanh nhân", "sansa", "pin trâu", "linh hoạt", "ultrabook"],
            "2 in 1 Convertible": ["cảm ứng", "xoay gập", "vẽ", "2 trong 1"],
            "Netbook": ["nhỏ gọn", "mini", "lướt web"]
        }

        user_demand = "Notebook"
        raw_demand = use_slot or "học tập"

        for key, keywords in mapping.items():
            if any(k in raw_demand.lower() for k in keywords):
                user_demand = key
                break

        conn = None
        try:
            conn = pyodbc.connect(DB_CONFIG)
            cursor = conn.cursor()

            # ===== BUILD QUERY ĐỘNG (Dấu lề cực kỳ quan trọng ở đây) =====
            conditions = ["Price_VND >= ?", "Price_VND < ?", "TypeName = ?"]
            params = [min_budget, max_budget, user_demand]

            # Lọc RAM
            if ram_slot:
                ram_numbers = re.findall(r"\d+", ram_slot)
                if ram_numbers:
                    ram_value = int(ram_numbers[0])
                    conditions.append("RAM_GB >= ?")
                    params.append(ram_value)

            # Lọc màn hình
            if screen_slot:
                screen_match = re.search(r"\d+\.?\d*", screen_slot)
                if screen_match:
                    screen_value = float(screen_match.group())
                    conditions.append("Inches = ?")
                    params.append(screen_value)

            # Lọc hãng
            if brand_slot:
                conditions.append("Company LIKE ?")
                params.append(f"%{brand_slot}%")

            query = f"""
                SELECT TOP 5 Company, Product, Price_VND, CPU_Type, RAM_GB, Memory, Inches
                FROM Laptop
                WHERE {" AND ".join(conditions)}
                ORDER BY Price_VND DESC
            """

            cursor.execute(query, params)
            rows = cursor.fetchall()

            # ===== TRẢ KẾT QUẢ =====
            if rows:
                selected_rows = random.sample(rows, min(len(rows), 3))
                selected_rows.sort(key=lambda x: x[2], reverse=True)

                budget_fmt = f"dưới {max_budget:,.0f}".replace(",", ".")
                if min_budget > 0:
                    budget_fmt = f"{min_budget:,.0f} - {max_budget:,.0f}".replace(",", ".")

                msg = f"✅ Với tầm giá {budget_fmt} VNĐ cho nhu cầu {raw_demand}, đây là 3 mẫu máy phù hợp nhất:\n\n"

                for row in selected_rows:
                    price = f"{row[2]:,.0f}".replace(",", ".")
                    msg += (
                        f"💻 **{row[0]} {row[1]}**\n"
                        f"⚙️ {row[3]} | RAM {row[4]}GB | "
                        f"💽 {row[5]} | 🖥️ {row[6]} inch\n"
                        f"💰 Giá: **{price} VNĐ**\n"
                        f"---------------------------\n"
                    )
                dispatcher.utter_message(text=msg)
            else:
                dispatcher.utter_message(text="Hic, kho em hiện chưa có máy phù hợp với yêu cầu này của bác rồi.")

        except Exception as e:
            print(f"Lỗi SQL tại action_laptop_recommend: {e}")
            dispatcher.utter_message(text="Kho dữ liệu đang bảo trì, bác đợi em xíu nhé!")

        finally:
            if conn:
                conn.close()

        # Reset các Slot để có thể bắt đầu mạch truyện mới mà không bị dính dữ liệu cũ
        return [
            SlotSet("laptop_budget", None),
            SlotSet("ram", None),
            SlotSet("screen_size", None),
            SlotSet("query_brand", None)
        ]


class ActionBuySpecificLaptop(Action):
    def name(self) -> Text:
        return "action_buy_specific_laptop"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker, domain: Dict[Text, Any]) -> List[Dict[Text, Any]]:
        # Lấy Intent hiện tại từ tin nhắn của người dùng
        intent = tracker.latest_message.get('intent', {}).get('name')
        laptop_names = list(tracker.get_latest_entity_values("laptop_name"))

        if not laptop_names:
            dispatcher.utter_message(text="Bác muốn hỏi máy nào nhỉ? Gõ tên để em check kho nha!")
            return []

        results = []
        try:
            conn = pyodbc.connect(DB_CONFIG)
            cursor = conn.cursor()
            seen_ids = set()  # Lọc trùng bằng ID sản phẩm để đảm bảo chính xác

            for name in laptop_names[:2]:
                # 1. Thử tìm cả cụm (Ví dụ: "Acer Aspire 7") để độ chính xác là cao nhất
                query_full = f"SELECT TOP 1 Company, Product, Price_VND, CPU_Type, RAM_GB, Memory, Inches, ID FROM Laptop WHERE (Company + ' ' + Product) LIKE ?"
                cursor.execute(query_full, (f"%{name}%",))
                row = cursor.fetchone()

                # 2. Nếu không thấy cả cụm mới "xé nhỏ" từ (Linh hoạt cho trường hợp gõ thiếu)
                if not row:
                    words = name.split()
                    if len(words) > 1:  # Chỉ xé nhỏ nếu có từ 2 từ trở lên
                        conditions = " AND ".join(["(Company + ' ' + Product) LIKE ?" for _ in words])
                        params = [f"%{w}%" for w in words]
                        query_words = f"SELECT TOP 1 Company, Product, Price_VND, CPU_Type, RAM_GB, Memory, Inches, ID FROM Laptop WHERE {conditions}"
                        cursor.execute(query_words, params)
                        row = cursor.fetchone()

                if row:
                    full_name = f"{row[0]} {row[1]}"
                    if row[7] not in seen_ids:
                        results.append(row)
                        seen_ids.add(row[7])
                if len(name.strip()) < 3: continue
                words = name.split()
                conditions = " AND ".join(["(Company + ' ' + Product) LIKE ?" for _ in words])
                params = [f"%{w}%" for w in words]

                # Truy vấn lấy thêm ID để lọc trùng
                query = f"SELECT TOP 1 Company, Product, Price_VND, CPU_Type, RAM_GB, Memory, Inches, ID FROM Laptop WHERE {conditions}"
                cursor.execute(query, params)
                row = cursor.fetchone()

                if row and row[7] not in seen_ids:
                    results.append(row)
                    seen_ids.add(row[7])

                # Chỉ lấy tối đa 2 máy khác nhau
                if len(results) >= 2:
                    break
            conn.close()

            if not results:
                dispatcher.utter_message(text="Tiếc quá, mẫu này hiện em đang hết hàng rồi.")

            # ĐIỀU KIỆN QUAN TRỌNG: Chỉ so sánh khi đúng Intent so sánh và có ít nhất 2 máy khác nhau
            elif intent == "compare_laptops" and len(results) >= 2:
                r1, r2 = results[0], results[1]
                msg = f"⚖️ **So sánh cấu hình:**\n\n"
                msg += f"1️⃣ **{r1[0]} {r1[1]}**\n👉 CPU: {r1[3]} | RAM: {r1[4]}GB | {r1[6]} inch\n\n"
                msg += f"2️⃣ **{r2[0]} {r2[1]}**\n👉 CPU: {r2[3]} | RAM: {r2[4]}GB | {r2[6]} inch\n"
                msg += "\n💡 Bác chọn con nào cấu hình cao hơn là dùng mượt hơn nhé!"
                dispatcher.utter_message(text=msg)

            # TẤT CẢ CÁC TRƯỜNG HỢP CÒN LẠI: Chỉ hiển thị 1 máy (kể cả khi NLU bắt nhầm nhiều thực thể)
            else:
                r = results[0]
                price = "{:,.0f}".format(r[2]).replace(",", ".")
                msg = f"✅ Thông số mẫu **{r[0]} {r[1]}**:\n"
                msg += f"⚙️ CPU: {r[3]} | RAM: {r[4]}GB | 💽 {r[5]} | 🖥️ {r[6]} inch\n"
                msg += f"💰 Giá: **{price} VNĐ**"
                dispatcher.utter_message(text=msg)

        except Exception as e:
            print(f"Lỗi: {e}")
            dispatcher.utter_message(text="Lỗi kết nối kho, bác chờ em tí nha!")
        return []


class ActionUtterHelpMessage(Action):
    def name(self) -> Text:
        return "action_utter_help_message"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker, domain: Dict[Text, Any]) -> List[Dict[Text, Any]]:
        dispatcher.utter_message(
            text="Dạ, em sẵn sàng hỗ trợ bác! Để tìm được máy chuẩn nhất, bác cần máy dùng cho nhu cầu gì (game, văn phòng, đồ họa...) và ngân sách bao nhiêu ạ?")
        return []