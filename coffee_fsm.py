from enum import Enum
from engine import ChatbotEngine

class BotState(Enum):
    ORDERING = "ORDERING"
    CONFIRMING = "CONFIRMING"
    COMPLETED = "COMPLETED"

class CoffeeFSM:
    def __init__(self):
        self.nlp = ChatbotEngine()
        self.state = BotState.ORDERING
        self.cart_dict = {}  # Format internal: {item_key: qty}
        self.response = ""

    @property
    def cart(self):
        """
        Mengembalikan isi keranjang dalam format List[Dict] 
        agar sesuai dengan iterasi di Slide 8:
        for i, item in enumerate(st.session_state.bot.cart):
            subtotal = item['price'] * item['qty']
        """
        cart_list = []
        for key, qty in self.cart_dict.items():
            if key in self.nlp.menu_data:
                item_data = self.nlp.menu_data[key]
                cart_list.append({
                    "item": key,
                    "qty": qty,
                    "price": item_data["price"],
                    "emoji": item_data["emoji"]
                })
        return cart_list

    @cart.setter
    def cart(self, value):
        """
        Memungkinkan penyetelan keranjang dari luar (misal dikosongkan).
        st.session_state.bot.cart = []
        """
        if isinstance(value, list) and len(value) == 0:
            self.cart_dict = {}
        elif isinstance(value, dict):
            self.cart_dict = value

    def get_response(self):
        """Mengambil respon chatbot terbaru"""
        return self.response

    def step(self, prompt=None):
        """
        Menjalankan satu langkah transisi state di FSM.
        Dapat menerima prompt berupa teks input user, atau None saat inisialisasi awal.
        """
        if prompt is None:
            # Inisialisasi awal (Slide 5)
            self.state = BotState.ORDERING
            self.response = "Halo! Mau pesan apa hari ini? Ketik 'menu' untuk melihat pilihan."
            return

        prompt_clean = prompt.strip()
        if not prompt_clean:
            self.response = "Ada yang bisa saya bantu? Silakan ketik pesanan Anda atau ketik 'menu'."
            return

        # --- TRANSISI STATE ---
        if self.state == BotState.ORDERING:
            intent = self.nlp.detect_intent(prompt_clean)

            if intent == "RESET":
                self.cart_dict = {}
                self.state = BotState.ORDERING
                self.response = "Sistem telah direset. Silakan pesan kembali! Mau pesan apa hari ini?"
            elif intent == "CANCEL_ALL":
                self.cart_dict = {}
                self.response = "Keranjang belanja Anda telah dikosongkan. Mau memesan menu lain?"
            elif intent == "ASK_MENU":
                menu_lines = ["Berikut adalah menu kami:"]
                for key, val in self.nlp.menu_data.items():
                    menu_lines.append(f"- {val['emoji']} **{key.capitalize()}** (Rp {val['price']:,}) - *{val['desc']}*")
                menu_lines.append("\nMau pesan apa hari ini?")
                self.response = "\n".join(menu_lines)
            elif intent == "CHECKOUT":
                if not self.cart_dict:
                    self.response = "Keranjang Anda masih kosong. Silakan masukkan pesanan Anda terlebih dahulu!"
                else:
                    self.state = BotState.CONFIRMING
                    summary_lines = ["Berikut adalah detail pesanan Anda:"]
                    total = 0
                    for i, (key, qty) in enumerate(self.cart_dict.items()):
                        val = self.nlp.menu_data[key]
                        subtotal = val['price'] * qty
                        total += subtotal
                        summary_lines.append(f"**{i+1}. {val['emoji']} {key.capitalize()}** ({qty}x) = Rp {subtotal:,}")
                    summary_lines.append(f"\n**Total Tagihan: Rp {total:,}**")
                    summary_lines.append("\nApakah pesanan Anda sudah benar? (Ketik **'ya'** untuk konfirmasi, **'tidak'** untuk membatalkan)")
                    self.response = "\n".join(summary_lines)
            else:
                # Proses kalimat pemesanan normal menggunakan NLP engine
                parsed_items = self.nlp.process_message(prompt_clean)
                if parsed_items:
                    self.cart_dict = self.nlp.update_cart(self.cart_dict, parsed_items)
                    # Cek apakah ada penambahan atau pengurangan
                    if any(item['action'] == 'add' for item in parsed_items):
                        self.response = "✅ Pesanan ditambahkan. Ada lagi? (Ketik 'bayar' untuk selesai)"
                    else:
                        self.response = "✅ Keranjang belanja berhasil diperbarui. Ada lagi?"
                else:
                    self.response = "Maaf, saya tidak mengerti maksud Anda. Anda bisa mengetik **'menu'** untuk melihat pilihan menu, atau langsung memesan seperti *'pesan 2 kopi'*."

        elif self.state == BotState.CONFIRMING:
            intent = self.nlp.detect_intent(prompt_clean)
            prompt_lower = prompt_clean.lower()

            if intent == "YES" or prompt_lower in ["ya", "yes", "oke", "ok", "betul", "siap"]:
                self.state = BotState.COMPLETED
                total = sum(self.nlp.menu_data[k]['price'] * q for k, q in self.cart_dict.items())
                self.response = f"🎉 **Terima kasih! Pesanan Anda telah dikonfirmasi dan sedang diproses.**\n\nSilakan lakukan pembayaran sebesar **Rp {total:,}** di kasir."
            elif intent == "NO" or prompt_lower in ["tidak", "no", "batal", "salah", "enggak"]:
                self.state = BotState.ORDERING
                self.response = "Pembayaran dibatalkan. Anda dapat melanjutkan pesanan atau mengetik **'menu'** untuk melihat pilihan."
            else:
                self.response = "Mohon jawab dengan **'ya'** untuk konfirmasi pesanan Anda, atau **'tidak'** untuk membatalkan."

        elif self.state == BotState.COMPLETED:
            # Jika bot sudah selesai dan user mengetik lagi, buat pesanan baru
            self.cart_dict = {}
            self.state = BotState.ORDERING
            self.step(prompt_clean)

# Alias FSM untuk menjamin kompatibilitas penuh dengan 'from coffee_fsm import FSM' dan 'CoffeeFSM()'
FSM = CoffeeFSM
