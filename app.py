import re, sqlite3
import streamlit as st
import ai, db

st.set_page_config(page_title="Kisan Dost", page_icon="🌾")
db.init()

def say(text):
    try:
        st.audio(ai.speak(text), format="audio/mp3")
    except Exception:
        st.warning("Audio is not available right now. Please read the text.")

def account_form(key, roles, agent_id=None):
    with st.form(key, clear_on_submit=False):
        name = st.text_input("Name")
        phone = st.text_input("Mobile number (03XXXXXXXXX)")
        pin = st.text_input("PIN (4 to 6 digits)", type="password")
        role = st.selectbox("I am a", roles)
        village = st.text_input("Village or city")
        lang = st.selectbox("Language", ["Urdu", "Sindhi"])
        if st.form_submit_button("Create account"):
            if not (name and village and re.fullmatch(r"03\d{9}", phone) and re.fullmatch(r"\d{4,6}", pin)):
                st.error("Fill every field with a valid mobile number and PIN.")
                return
            try:
                db.register(name, phone, pin, role, village, lang, agent_id)
                st.success("Account created.")
            except sqlite3.IntegrityError:
                st.error("This mobile number is already registered.")

def price_board():
    st.dataframe(db.query("SELECT crop, market, price AS pkr_per_maund, source, updated FROM prices"),
                 hide_index=True)

def new_listing(farmer):
    st.write("Press the microphone and say, for example: **میرے پاس 50 من گندم ہے**")
    audio = st.audio_input("Speak about your crop")
    typed = st.text_input("Or type it (Roman Urdu also works)")
    if st.button("Understand my crop", type="primary"):
        try:
            text = ai.transcribe(audio, farmer["lang"]) if audio else typed
            if not text:
                st.warning("Please speak or type first.")
            else:
                st.session_state.draft = {**ai.extract(text), "text": text, "farmer": farmer["id"]}
        except Exception as e:
            st.error(f"AI could not process this. Try again. ({type(e).__name__})")
    draft = st.session_state.get("draft")
    if not draft or draft["farmer"] != farmer["id"]:
        return
    st.info(f"You said: {draft['text']}")
    with st.form("confirm"):
        crop = st.text_input("Crop", draft["crop"])
        qty = st.number_input("Quantity (maunds)", 0.0, value=draft["qty"])
        price = st.number_input("Expected price per maund, PKR (0 = open)", 0.0, value=draft["price"])
        if st.form_submit_button("Confirm and publish"):
            if not crop.strip() or qty <= 0:
                st.error("Crop and quantity are required.")
            else:
                db.run("INSERT INTO listings(farmer_id,crop,qty,price,village) VALUES(?,?,?,?,?)",
                       (farmer["id"], crop.strip().title(), qty, price, farmer["village"]))
                del st.session_state.draft
                st.success("Your crop is now in the market.")
    if st.button("🔊 Read it back"):
        say(f"فصل {draft['crop']}، مقدار {draft['qty']:g} من، قیمت {draft['price']:g} روپے")

def my_offers(farmer):
    listings = db.query("SELECT * FROM listings WHERE farmer_id=? AND status!='removed' ORDER BY id DESC",
                        (farmer["id"],))
    if not listings:
        st.info("No crops listed yet. Add one in the New crop tab.")
    for item in listings:
        st.subheader(f"{item['crop']}, {item['qty']:g} maunds ({item['status']})")
        offers = db.query("SELECT o.*, u.name, u.phone FROM offers o JOIN users u ON u.id=o.buyer_id "
                          "WHERE listing_id=? ORDER BY o.price DESC", (item["id"],))
        if not offers:
            st.caption("No offers yet.")
        for o in offers:
            st.write(f"{o['name']}: **PKR {o['price']:,.0f}** per maund for {o['qty']:g} maunds. "
                     f"Total PKR {o['price'] * o['qty']:,.0f}. {o['terms']}")
            if o["status"] == "accepted":
                st.success(f"Accepted. Call the buyer: {o['phone']}")
            if st.button("🔊 Listen", key=f"say{o['id']}"):
                say(f"{o['name']} نے {o['qty']:g} من کے لیے {o['price']:g} روپے فی من کی پیشکش کی ہے")
            if item["status"] == "open" and st.button("Accept this offer", key=f"acc{o['id']}"):
                db.accept_offer(o["id"], item["id"])
                st.rerun()

def farmer_screen(farmer):
    a, b, c = st.tabs(["New crop", "Offers", "Market prices"])
    with a: new_listing(farmer)
    with b: my_offers(farmer)
    with c: price_board()

def buyer_screen(user):
    a, b, c = st.tabs(["Marketplace", "My offers", "Market prices"])
    with a:
        search = st.text_input("Search by crop or village")
        rows = db.query("SELECT * FROM listings WHERE status='open' AND (crop LIKE ? OR village LIKE ?) "
                        "ORDER BY id DESC", (f"%{search}%", f"%{search}%"))
        if not rows:
            st.info("No open crops match.")
        for r in rows:
            asked = f"PKR {r['price']:,.0f}" if r["price"] else "open to offers"
            with st.expander(f"{r['crop']}, {r['qty']:g} maunds, {r['village']} ({asked})"):
                with st.form(f"offer{r['id']}"):
                    price = st.number_input("Your price per maund (PKR)", 1.0, value=r["price"] or 1000.0)
                    qty = st.number_input("Quantity (maunds)", 0.1, r["qty"], r["qty"])
                    terms = st.text_input("Conditions (pickup, payment)")
                    if st.form_submit_button("Send offer"):
                        db.run("INSERT INTO offers(listing_id,buyer_id,price,qty,terms) "
                               "SELECT ?,?,?,?,? FROM listings WHERE id=? AND status='open'",
                               (r["id"], user["id"], price, qty, terms, r["id"]))
                        st.success("Offer sent.")
    with b:
        st.dataframe(db.query(
            "SELECT l.crop, o.qty, o.price, o.status, CASE WHEN o.status='accepted' THEN u.phone END AS farmer_phone "
            "FROM offers o JOIN listings l ON l.id=o.listing_id JOIN users u ON u.id=l.farmer_id "
            "WHERE o.buyer_id=?", (user["id"],)), hide_index=True)
    with c: price_board()

def agent_screen(user):
    a, b = st.tabs(["Help a farmer", "Register a farmer"])
    with b: account_form("agent_reg", ["Farmer"], user["id"])
    with a:
        farmers = db.query("SELECT * FROM users WHERE agent_id=?", (user["id"],))
        if not farmers:
            st.info("Register a farmer first.")
            return
        farmer = st.selectbox("Farmer", farmers, format_func=lambda f: f"{f['name']} ({f['phone']})")
        farmer_screen(farmer)

def admin_screen():
    st.subheader("Buyers and agents waiting for approval")
    for u in db.query("SELECT * FROM users WHERE approved=0"):
        st.write(f"{u['name']}, {u['role']}, {u['phone']}, {u['village']}")
        if st.button("Approve", key=f"ok{u['id']}"):
            db.run("UPDATE users SET approved=1 WHERE id=?", (u["id"],))
            st.rerun()
    st.subheader("Open listings")
    for r in db.query("SELECT * FROM listings WHERE status='open'"):
        if st.button(f"Remove: {r['crop']}, {r['qty']:g} maunds, {r['village']}", key=f"rm{r['id']}"):
            db.run("UPDATE listings SET status='removed' WHERE id=?", (r["id"],))
            st.rerun()
    st.subheader("Add a market price")
    with st.form("price", clear_on_submit=True):
        crop, market = st.text_input("Crop"), st.text_input("Market")
        price = st.number_input("PKR per maund", 0.0)
        source = st.text_input("Source")
        if st.form_submit_button("Save price") and crop and market and price and source:
            db.run("INSERT INTO prices(crop,market,price,source,updated) VALUES(?,?,?,?,date('now'))",
                   (crop.title(), market, price, source))
    price_board()

st.title("🌾 Kisan Dost")
st.caption("Your voice. Your crop. Your market.")
user = st.session_state.get("user")

if st.session_state.get("admin"):
    if st.sidebar.button("Log out"):
        st.session_state.clear(); st.rerun()
    admin_screen()
elif user:
    user = db.query("SELECT * FROM users WHERE id=?", (user,))[0]
    st.sidebar.write(f"{user['name']} ({user['role']})")
    if st.sidebar.button("Log out"):
        st.session_state.clear(); st.rerun()
    if not user["approved"]:
        st.info("Your account is waiting for admin approval.")
    else:
        {"Farmer": farmer_screen, "Buyer": buyer_screen, "Agent": agent_screen}[user["role"]](user)
else:
    a, b, c = st.tabs(["Log in", "Register", "Admin"])
    with a:
        phone = st.text_input("Mobile number", key="lp")
        pin = st.text_input("PIN", type="password", key="lpin")
        if st.button("Log in"):
            found = db.login(phone, pin)
            if found:
                st.session_state.user = found["id"]; st.rerun()
            st.error("Wrong number or PIN.")
    with b:
        account_form("signup", ["Farmer", "Buyer", "Agent"])
    with c:
        password = st.text_input("Admin password", type="password")
        if st.button("Open admin"):
            if password and password == st.secrets.get("ADMIN_PASSWORD"):
                st.session_state.admin = True; st.rerun()
            st.error("Wrong password.")
