import os
import sqlite3
from datetime import date

import pandas as pd
import streamlit as st

from qr_manager import generate_farm_qr

DB = "dairy_farm.db"

st.set_page_config(
    page_title="Dairy Management System",
    page_icon="🐄",
    layout="wide"
)

def connect():
    return sqlite3.connect(DB, check_same_thread=False)

def setup():
    with connect() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS animals(
            animal_id TEXT PRIMARY KEY,
            name TEXT,
            animal_type TEXT NOT NULL,
            breed TEXT,
            age REAL,
            purchase_date TEXT,
            health_status TEXT,
            notes TEXT
        );

        CREATE TABLE IF NOT EXISTS milk(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            animal_id TEXT NOT NULL,
            record_date TEXT NOT NULL,
            session TEXT NOT NULL,
            litres REAL NOT NULL
        );

        CREATE TABLE IF NOT EXISTS feed(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            record_date TEXT NOT NULL,
            animal_id TEXT,
            feed_type TEXT NOT NULL,
            quantity REAL NOT NULL,
            unit TEXT NOT NULL,
            cost REAL NOT NULL,
            notes TEXT
        );

        CREATE TABLE IF NOT EXISTS health(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            animal_id TEXT NOT NULL,
            record_date TEXT NOT NULL,
            record_type TEXT NOT NULL,
            description TEXT,
            next_due_date TEXT,
            cost REAL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS sales(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sale_date TEXT NOT NULL,
            customer TEXT NOT NULL,
            litres REAL NOT NULL,
            rate REAL NOT NULL,
            total REAL NOT NULL,
            payment_status TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS expenses(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            expense_date TEXT NOT NULL,
            category TEXT NOT NULL,
            description TEXT,
            amount REAL NOT NULL
        );
        """)
        con.commit()

def run(sql, params=()):
    with connect() as con:
        con.execute(sql, params)
        con.commit()

def df(sql, params=()):
    with connect() as con:
        return pd.read_sql_query(sql, con, params=params)

def download_csv(data, filename, label):
    if not data.empty:
        st.download_button(
            label,
            data.to_csv(index=False).encode("utf-8"),
            filename,
            "text/csv"
        )

setup()
today = date.today().isoformat()

st.title("🐄 Dairy Management System")
st.caption("A centralized digital platform for managing dairy activities.")

# This application uses one QR code for the whole website.
# It does not identify an individual animal.
scanned_animal_id = ""

# SIDEBAR MENU
menu_options = [
    "Dashboard",
    "Animal Management",
    "QR Code Management",
    "Animal Profile",
    "Milk Production",
    "Feed Management",
    "Health & Vaccination",
    "Milk Sales",
    "Expense Management",
    "Income & Profit",
    "Reports",
    "Database Backup"
]

# The  QR opens the website root, so Dashboard is the default page.
default_page = "Dashboard"

menu = st.sidebar.radio(
    "MAIN MENU",
    menu_options,
    index=menu_options.index(default_page)
)

app_url = st.sidebar.text_input(
    "Deployed Website URL",
    placeholder="https://your-app.streamlit.app"
).strip()

animals = df("SELECT animal_id FROM animals ORDER BY animal_id")
animal_ids = animals["animal_id"].tolist()

# DASHBOARD
if menu == "Dashboard":
    st.header("Farm Overview")

    animal_count = len(animal_ids)

    milk_today = df(
        "SELECT COALESCE(SUM(litres),0) v FROM milk WHERE record_date=?",
        (today,)
    ).iloc[0]["v"]

    sales_today = df(
        "SELECT COALESCE(SUM(total),0) v FROM sales WHERE sale_date=?",
        (today,)
    ).iloc[0]["v"]

    feed_today = df(
        "SELECT COALESCE(SUM(cost),0) v FROM feed WHERE record_date=?",
        (today,)
    ).iloc[0]["v"]

    other_exp = df(
        "SELECT COALESCE(SUM(amount),0) v FROM expenses WHERE expense_date=?",
        (today,)
    ).iloc[0]["v"]

    a, b, c, d, e = st.columns(5)
    a.metric("Animals", animal_count)
    b.metric("Milk Today", f"{milk_today:.1f} L")
    c.metric("Sales Today", f"₹{sales_today:,.0f}")
    d.metric("Feed Cost Today", f"₹{feed_today:,.0f}")
    e.metric("Other Expenses", f"₹{other_exp:,.0f}")

    st.subheader("Recent Milk Records")
    recent = df("""
        SELECT record_date Date, animal_id Animal,
               session Session, litres Litres
        FROM milk
        ORDER BY id DESC
        LIMIT 8
    """)
    st.dataframe(recent, width="stretch")

    st.subheader("Upcoming Vaccinations / Health Follow-ups")
    upcoming = df("""
        SELECT animal_id Animal, record_type Type,
               description Details, next_due_date Due_Date
        FROM health
        WHERE next_due_date IS NOT NULL
          AND next_due_date >= ?
        ORDER BY next_due_date
        LIMIT 10
    """, (today,))
    st.dataframe(upcoming, width="stretch")

# ANIMAL MANAGEMENT
elif menu == "Animal Management":
    st.header("🐄 Animal Management")

    t1, t2, t3 = st.tabs(["Add Animal", "View Animals", "Update / Delete"])

    with t1:
        with st.form("animal_add"):
            aid = st.text_input("Animal ID (e.g. C001)").strip().upper()
            name = st.text_input("Animal Name (optional)")
            typ = st.selectbox("Animal Type", ["Cow", "Buffalo", "Other"])
            breed = st.text_input("Breed")
            age = st.number_input("Age in years", 0.0, 30.0, 2.0, 0.5)
            pdate = st.date_input("Purchase Date")
            status = st.selectbox(
                "Health Status",
                ["Healthy", "Under Treatment", "Pregnant", "Other"]
            )
            notes = st.text_area("Additional Notes")

            if st.form_submit_button("Save Animal"):
                if not aid:
                    st.error("Animal ID is required.")
                else:
                    try:
                        run(
                            "INSERT INTO animals VALUES(?,?,?,?,?,?,?,?)",
                            (aid, name, typ, breed, age,
                             pdate.isoformat(), status, notes)
                        )
                        st.success("Animal saved.")
                        st.rerun()
                    except sqlite3.IntegrityError:
                        st.error("Animal ID already exists.")

    with t2:
        data = df("SELECT * FROM animals ORDER BY animal_id")
        st.dataframe(data, width="stretch")
        download_csv(data, "animals.csv", "Download animal records")

    with t3:
        if not animal_ids:
            st.info("No animals registered.")
        else:
            aid = st.selectbox("Choose animal", animal_ids, key="animal_edit")
            old = df(
                "SELECT * FROM animals WHERE animal_id=?",
                (aid,)
            ).iloc[0]

            with st.form("animal_update"):
                breed2 = st.text_input("Breed", str(old["breed"] or ""))
                age2 = st.number_input(
                    "Age", 0.0, 30.0, float(old["age"] or 0)
                )

                status_options = [
                    "Healthy", "Under Treatment", "Pregnant", "Other"
                ]
                old_status = old["health_status"]
                status_index = (
                    status_options.index(old_status)
                    if old_status in status_options else 3
                )
                status2 = st.selectbox(
                    "Health Status",
                    status_options,
                    index=status_index
                )

                if st.form_submit_button("Update"):
                    run(
                        """UPDATE animals
                           SET breed=?, age=?, health_status=?
                           WHERE animal_id=?""",
                        (breed2, age2, status2, aid)
                    )
                    st.success("Animal updated.")
                    st.rerun()

            if st.button("Delete animal", key="delete_animal"):
                run("DELETE FROM animals WHERE animal_id=?", (aid,))
                st.warning(
                    "Animal deleted. Historical records are retained."
                )
                st.rerun()

# QR CODE MANAGEMENT
elif menu == "QR Code Management":
    st.header("📱 Dairy Management System QR Code")
    st.write(
        "Generate one  QR code to open the complete "
        "Dairy Management System."
    )
    st.info(
        "This is one QR code for the whole website. "
        "It does not generate separate QR codes for individual animals."
    )

    if not app_url.startswith("https://"):
        st.warning(
            "Enter your deployed HTTPS website URL in the sidebar."
        )
    else:
        if st.button("Generate QR Code", type="primary"):
            try:
                filename, website_link = generate_farm_qr(app_url)
                st.session_state["farm_qr_file"] = filename
                st.session_state["farm_qr_url"] = website_link
                st.success(" QR code generated successfully!")
            except Exception as error:
                st.error(f"QR Code Error: {error}")

    if "farm_qr_file" in st.session_state:
        qr_file = st.session_state["farm_qr_file"]

        if os.path.exists(qr_file):
            st.subheader(" QR Code")
            st.image(qr_file, width=250)
            st.write("Website link:")
            st.code(st.session_state["farm_qr_url"])

            with open(qr_file, "rb") as file:
                st.download_button(
                    label="Download QR Code",
                    data=file.read(),
                    file_name="Dairy_Management_System_QR.png",
                    mime="image/png"
                )

# MILK PRODUCTION
elif menu == "Milk Production":
    st.header("🥛 Milk Production")

    if not animal_ids:
        st.warning("Register animals first.")
    else:
        st.subheader("Add Milk Production")

        with st.form("milk_add"):
            aid = st.selectbox("Animal", animal_ids)
            rdate = st.date_input("Production Date", value=date.today())
            session = st.selectbox("Session", ["Morning", "Evening"])
            litres = st.number_input(
                "Milk quantity (litres)",
                min_value=0.0,
                step=0.5
            )

            save = st.form_submit_button("Save Production")

            if save:
                if litres <= 0:
                    st.error("Enter a quantity greater than zero.")
                else:
                    existing = df(
                        """SELECT id FROM milk
                           WHERE animal_id=? AND record_date=? AND session=?""",
                        (aid, rdate.isoformat(), session)
                    )

                    if not existing.empty:
                        st.error(
                            "Record already exists for this session."
                        )
                    else:
                        run(
                            """INSERT INTO milk
                               (animal_id, record_date, session, litres)
                               VALUES (?, ?, ?, ?)""",
                            (aid, rdate.isoformat(), session, litres)
                        )
                        st.success("Milk record saved!")
                        st.rerun()

        st.divider()
        st.subheader("View and Edit Milk Records")

        selected_date = st.date_input(
            "Select date to view or edit records",
            value=date.today(),
            key="milk_selected_date"
        )
        selected_day = selected_date.isoformat()

        data = df(
            """SELECT id, animal_id, record_date, session, litres
               FROM milk
               WHERE record_date=?
               ORDER BY id""",
            (selected_day,)
        )

        if data.empty:
            st.info("No milk records found for this date.")
        else:
            st.write(
                "Edit the Session or Litres cells, then click Save Changes."
            )

            editable_data = data.rename(columns={
                "id": "ID",
                "animal_id": "Animal ID",
                "record_date": "Record Date",
                "session": "Session",
                "litres": "Litres"
            })

            edited_data = st.data_editor(
                editable_data,
                width="stretch",
                hide_index=True,
                num_rows="fixed",
                disabled=["ID", "Animal ID", "Record Date"],
                column_config={
                    "Session": st.column_config.SelectboxColumn(
                        "Session",
                        options=["Morning", "Evening"],
                        required=True
                    ),
                    "Litres": st.column_config.NumberColumn(
                        "Litres",
                        min_value=0.01,
                        step=0.5,
                        format="%.2f"
                    )
                },
                key="milk_editable_table"
            )

            if st.button("Save Changes", type="primary"):
                duplicate = edited_data.duplicated(
                    subset=["Animal ID", "Record Date", "Session"],
                    keep=False
                )

                if duplicate.any():
                    st.error(
                        "Duplicate session found. An animal cannot have "
                        "two records for the same date and session."
                    )
                elif (edited_data["Litres"] <= 0).any():
                    st.error("Litres must be greater than zero.")
                else:
                    try:
                        with connect() as con:
                            for _, row in edited_data.iterrows():
                                con.execute(
                                    """UPDATE milk
                                       SET session=?, litres=?
                                       WHERE id=?""",
                                    (
                                        row["Session"],
                                        float(row["Litres"]),
                                        int(row["ID"])
                                    )
                                )
                            con.commit()

                        st.success("Milk records updated successfully!")
                        st.rerun()
                    except sqlite3.Error as error:
                        st.error(f"Unable to update records: {error}")

            # Re-read the database after edits for accurate totals.
            refreshed_data = df(
                """SELECT id, animal_id, record_date, session, litres
                   FROM milk
                   WHERE record_date=?
                   ORDER BY id""",
                (selected_day,)
            )

            st.subheader("Daily Milk Calculation")

            morning_total = refreshed_data.loc[
                refreshed_data["session"] == "Morning", "litres"
            ].sum()

            evening_total = refreshed_data.loc[
                refreshed_data["session"] == "Evening", "litres"
            ].sum()

            a, b, c = st.columns(3)
            a.metric("Morning Milk", f"{morning_total:.2f} L")
            b.metric("Evening Milk", f"{evening_total:.2f} L")
            c.metric(
                "Total Milk",
                f"{morning_total + evening_total:.2f} L"
            )

            download_csv(
                refreshed_data,
                "milk_production.csv",
                "Download selected date's milk records"
            )

# FEED MANAGEMENT
elif menu == "Feed Management":
    st.header("🌾 Feed Management")
    st.write(
        "Record feed given to animals. Feed cost is included "
        "in the profit calculation."
    )

    with st.form("feed_add"):
        fdate = st.date_input("Feed Date")
        aid = st.selectbox(
            "Animal (optional)",
            ["Whole farm"] + animal_ids
        )
        ftype = st.selectbox(
            "Feed Type",
            [
                "Green Fodder", "Dry Fodder", "Silage",
                "Concentrate", "Mineral Mixture", "Other"
            ]
        )
        qty = st.number_input("Quantity", 0.0, step=0.5)
        unit = st.selectbox("Unit", ["kg", "litre", "bag", "bundle"])
        cost = st.number_input("Cost of this feed (₹)", 0.0, step=10.0)
        notes = st.text_input("Notes")

        if st.form_submit_button("Save feed record"):
            if qty <= 0:
                st.error("Quantity must be greater than zero.")
            else:
                run(
                    """INSERT INTO feed
                       (record_date, animal_id, feed_type, quantity,
                        unit, cost, notes)
                       VALUES(?,?,?,?,?,?,?)""",
                    (
                        fdate.isoformat(),
                        None if aid == "Whole farm" else aid,
                        ftype, qty, unit, cost, notes
                    )
                )
                st.success("Feed record saved.")
                st.rerun()

    st.divider()
    st.subheader("📋 Saved Feed Records")

    data = df("SELECT * FROM feed ORDER BY record_date DESC, id DESC")

    if not data.empty:
        editable_data = data.copy()
        editable_data["Delete"] = False

        edited_data = st.data_editor(
            editable_data,
            width="stretch",
            hide_index=True,
            key="feed_edit_table",
            column_config={
                "id": st.column_config.NumberColumn("ID", disabled=True),
                "record_date": st.column_config.TextColumn("Feed Date"),
                "animal_id": st.column_config.SelectboxColumn(
                    "Animal",
                    options=[None] + animal_ids
                ),
                "feed_type": st.column_config.SelectboxColumn(
                    "Feed Type",
                    options=[
                        "Green Fodder", "Dry Fodder", "Silage",
                        "Concentrate", "Mineral Mixture", "Other"
                    ]
                ),
                "quantity": st.column_config.NumberColumn(
                    "Quantity", min_value=0.01, step=0.5
                ),
                "unit": st.column_config.SelectboxColumn(
                    "Unit",
                    options=["kg", "litre", "bag", "bundle"]
                ),
                "cost": st.column_config.NumberColumn(
                    "Cost (₹)", min_value=0.0, step=10.0
                ),
                "notes": st.column_config.TextColumn("Notes"),
                "Delete": st.column_config.CheckboxColumn(
                    "Select to Delete"
                )
            },
            disabled=["id"]
        )

        st.caption(
            "Edit fields directly in the table. "
            "Tick Delete for records you want to remove."
        )

        col1, col2 = st.columns(2)

        with col1:
            if st.button("💾 Save Changes", key="save_feed_edit"):
                valid = True

                for _, row in edited_data.iterrows():
                    if bool(row["Delete"]):
                        continue
                    if (
                        not str(row["feed_type"]).strip()
                        or float(row["quantity"]) <= 0
                        or float(row["cost"]) < 0
                    ):
                        valid = False
                        break

                if not valid:
                    st.error("Please check feed type, quantity and cost.")
                else:
                    with connect() as con:
                        for _, row in edited_data.iterrows():
                            if bool(row["Delete"]):
                                continue

                            animal_value = row["animal_id"]
                            if pd.isna(animal_value) or animal_value == "":
                                animal_value = None

                            notes_value = (
                                "" if pd.isna(row["notes"])
                                else str(row["notes"])
                            )

                            con.execute(
                                """UPDATE feed
                                   SET record_date=?, animal_id=?,
                                       feed_type=?, quantity=?,
                                       unit=?, cost=?, notes=?
                                   WHERE id=?""",
                                (
                                    str(row["record_date"]),
                                    animal_value,
                                    str(row["feed_type"]),
                                    float(row["quantity"]),
                                    str(row["unit"]),
                                    float(row["cost"]),
                                    notes_value,
                                    int(row["id"])
                                )
                            )
                        con.commit()

                    st.success("Feed records updated successfully!")
                    st.rerun()

        with col2:
            if st.button("🗑️ Delete Selected", key="delete_feed_edit"):
                delete_ids = edited_data.loc[
                    edited_data["Delete"] == True, "id"
                ].tolist()

                if not delete_ids:
                    st.warning("Please select a record to delete.")
                else:
                    with connect() as con:
                        for record_id in delete_ids:
                            con.execute(
                                "DELETE FROM feed WHERE id=?",
                                (int(record_id),)
                            )
                        con.commit()

                    st.success(
                        f"{len(delete_ids)} feed record(s) deleted."
                    )
                    st.rerun()
    else:
        st.info("No feed records available. Add your first feed record.")

    download_csv(data, "feed_records.csv", "Download feed records")

# HEALTH AND VACCINATION
elif menu == "Health & Vaccination":
    st.header("💉 Animal Health & Vaccination")

    if not animal_ids:
        st.warning("Register animals first.")
    else:
        with st.form("health_add"):
            aid = st.selectbox("Animal", animal_ids)
            rdate = st.date_input("Record Date")
            rtype = st.selectbox(
                "Record Type",
                [
                    "Vaccination", "Medical Treatment", "Check-up",
                    "Deworming", "Other"
                ]
            )
            desc = st.text_area("Vaccine / medicine / health details")
            due = st.date_input(
                "Next due date (select today if not applicable)"
            )
            cost = st.number_input("Treatment cost (₹)", 0.0, step=10.0)

            if st.form_submit_button("Save health record"):
                due_value = None if due == date.today() else due.isoformat()
                run(
                    """INSERT INTO health
                       (animal_id, record_date, record_type,
                        description, next_due_date, cost)
                       VALUES(?,?,?,?,?,?)""",
                    (
                        aid, rdate.isoformat(), rtype,
                        desc, due_value, cost
                    )
                )
                st.success("Health record saved.")
                st.rerun()

    data = df("SELECT * FROM health ORDER BY record_date DESC, id DESC")
    st.dataframe(data, width="stretch")
    download_csv(data, "health_vaccination.csv", "Download health records")

# MILK SALES
elif menu == "Milk Sales":
    st.header("💰 Milk Sales")

    with st.form("sale_add"):
        sdate = st.date_input("Sale Date")
        customer = st.text_input("Customer Name")
        litres = st.number_input("Quantity sold (litres)", 0.0, step=0.5)
        rate = st.number_input(
            "Rate per litre (₹)", 0.0, value=40.0, step=1.0
        )
        status = st.selectbox(
            "Payment Status",
            ["Paid", "Pending", "Partially Paid"]
        )
        st.write(f"Total amount: ₹{litres * rate:,.2f}")

        if st.form_submit_button("Save sale"):
            if not customer.strip() or litres <= 0 or rate <= 0:
                st.error("Enter valid customer, quantity and rate.")
            else:
                run(
                    """INSERT INTO sales
                       (sale_date, customer, litres, rate, total, payment_status)
                       VALUES(?,?,?,?,?,?)""",
                    (
                        sdate.isoformat(), customer.strip(), litres,
                        rate, litres * rate, status
                    )
                )
                st.success("Sale saved.")
                st.rerun()

    data = df("SELECT * FROM sales ORDER BY sale_date DESC, id DESC")
    st.dataframe(data,width="stretch")
    download_csv(data, "sales.csv", "Download sales")

# EXPENSE MANAGEMENT
elif menu == "Expense Management":
    st.header("📒 Other Expenses")
    st.caption(
        "Feed costs and health treatment costs are recorded in their own modules."
    )

    with st.form("expense_add"):
        edate = st.date_input("Expense Date")
        category = st.selectbox(
            "Category",
            [
                "Labour", "Electricity", "Transport", "Equipment",
                "Water", "Maintenance", "Other"
            ]
        )
        desc = st.text_input("Description")
        amount = st.number_input("Amount (₹)", 0.0, step=50.0)

        if st.form_submit_button("Save expense"):
            if amount <= 0:
                st.error("Amount must be greater than zero.")
            else:
                run(
                    """INSERT INTO expenses
                       (expense_date, category, description, amount)
                       VALUES(?,?,?,?)""",
                    (edate.isoformat(), category, desc, amount)
                )
                st.success("Expense saved.")
                st.rerun()

    data = df(
        "SELECT * FROM expenses ORDER BY expense_date DESC, id DESC"
    )
    st.dataframe(data, width="stretch")
    download_csv(data, "expenses.csv", "Download expenses")

# INCOME AND PROFIT
elif menu == "Income & Profit":
    st.header("📈 Income & Profit Analysis")

    start = st.date_input(
        "From", date.today().replace(day=1), key="profit_start"
    )
    end = st.date_input("To", date.today(), key="profit_end")

    if start > end:
        st.error("Start date must not be after end date.")
    else:
        s, e = start.isoformat(), end.isoformat()

        revenue = float(df(
            """SELECT COALESCE(SUM(total),0) v FROM sales
               WHERE sale_date BETWEEN ? AND ?""",
            (s, e)
        ).iloc[0]["v"])

        feed_cost = float(df(
            """SELECT COALESCE(SUM(cost),0) v FROM feed
               WHERE record_date BETWEEN ? AND ?""",
            (s, e)
        ).iloc[0]["v"])

        health_cost = float(df(
            """SELECT COALESCE(SUM(cost),0) v FROM health
               WHERE record_date BETWEEN ? AND ?""",
            (s, e)
        ).iloc[0]["v"])

        other_cost = float(df(
            """SELECT COALESCE(SUM(amount),0) v FROM expenses
               WHERE expense_date BETWEEN ? AND ?""",
            (s, e)
        ).iloc[0]["v"])

        total_cost = feed_cost + health_cost + other_cost
        profit = revenue - total_cost

        pending_sales = float(df(
            """SELECT COALESCE(SUM(total),0) v FROM sales
               WHERE sale_date BETWEEN ? AND ?
                 AND payment_status != ?""",
            (s, e, "Paid")
        ).iloc[0]["v"])

        a, b, c, d = st.columns(4)
        a.metric("Recorded Sales", f"₹{revenue:,.2f}")
        b.metric("Total Costs", f"₹{total_cost:,.2f}")
        c.metric("Estimated Profit / Loss", f"₹{profit:,.2f}")
        d.metric("Pending Sales", f"₹{pending_sales:,.2f}")

        st.write("Cost breakdown")
        st.dataframe(
            pd.DataFrame({
                "Cost Type": ["Feed", "Health", "Other"],
                "Amount (₹)": [feed_cost, health_cost, other_cost]
            }),
            width="stretch"
        )

        st.info(
            "This is an estimate based on recorded sales and costs. "
            "It is not audited accounting profit; unpaid sales are included "
            "in recorded sales."
        )

# REPORTS
elif menu == "Reports":
    st.header("📊 Reports")

    start = st.date_input(
        "Report from", date.today().replace(day=1), key="rep_start"
    )
    end = st.date_input("Report to", date.today(), key="rep_end")

    if start > end:
        st.error("Invalid date range.")
    else:
        s, e = start.isoformat(), end.isoformat()

        milk_report = df("""
            SELECT record_date Date, SUM(litres) Litres
            FROM milk
            WHERE record_date BETWEEN ? AND ?
            GROUP BY record_date
            ORDER BY record_date
        """, (s, e))

        sales_report = df("""
            SELECT sale_date Date, SUM(total) Sales,
                   SUM(litres) Litres_Sold
            FROM sales
            WHERE sale_date BETWEEN ? AND ?
            GROUP BY sale_date
            ORDER BY sale_date
        """, (s, e))

        feed_report = df("""
            SELECT feed_type Feed, SUM(quantity) Quantity,
                   unit Unit, SUM(cost) Cost
            FROM feed
            WHERE record_date BETWEEN ? AND ?
            GROUP BY feed_type, unit
        """, (s, e))

        st.subheader("Daily Milk Production")
        if milk_report.empty:
            st.info("No milk data for this period.")
        else:
            st.line_chart(milk_report.set_index("Date")["Litres"])
            st.dataframe(milk_report, width="stretch")

        st.subheader("Sales Report")
        st.dataframe(sales_report, width="stretch")

        st.subheader("Feed Usage Report")
        st.dataframe(feed_report, width="stretch")

        download_csv(milk_report, "milk_report.csv", "Download milk report")
        download_csv(sales_report, "sales_report.csv", "Download sales report")
        download_csv(feed_report, "feed_report.csv", "Download feed report")

# DATABASE BACKUP
elif menu == "Database Backup":
    st.header("🗄️ Database Backup")

    if os.path.exists(DB):
        with open(DB, "rb") as file:
            st.download_button(
                "Download complete database",
                file,
                "dairy_farm_backup.db",
                "application/octet-stream"
            )

    st.warning(
        "Download backups regularly. Do not delete dairy_farm.db "
        "while the app is running."
    )

# ANIMAL PROFILE
elif menu == "Animal Profile":
    st.header("🐄 Individual Animal Profile")

    if not animal_ids:
        st.warning("Register animals first.")
    else:
        selected_id = st.selectbox(
            "Select Animal",
            animal_ids,
            key="profile_animal_select"
        )

        animal = df(
            "SELECT * FROM animals WHERE animal_id=?",
            (selected_id,)
        )

        if not animal.empty:
            info = animal.iloc[0]

            st.subheader(
                f'{info["name"] or "Unnamed"} ({selected_id})'
            )

            c1, c2, c3 = st.columns(3)
            c1.metric("Animal Type", info["animal_type"])
            c2.metric("Breed", info["breed"] or "Not entered")
            c3.metric(
                "Health Status",
                info["health_status"] or "Unknown"
            )

            milk_data = df(
                """SELECT record_date, session, litres
                   FROM milk
                   WHERE animal_id=?
                   ORDER BY record_date DESC, id DESC""",
                (selected_id,)
            )

            total_milk = (
                float(milk_data["litres"].sum())
                if not milk_data.empty else 0
            )

            st.divider()
            st.subheader("📋 Animal Details")

            c1, c2, c3 = st.columns(3)
            c1.metric(
                "Age",
                f'{info["age"]} years'
                if pd.notna(info["age"]) else "Not entered"
            )
            c2.metric(
                "Purchase Date",
                info["purchase_date"] or "Not entered"
            )
            c3.metric("Total Milk Production", f"{total_milk:.2f} L")

            st.write("**Additional Notes:**")
            st.write(info["notes"] or "No additional notes.")

            st.divider()
            st.subheader("🥛 Milk Production History")

            if not milk_data.empty:
                morning = milk_data.loc[
                    milk_data["session"] == "Morning", "litres"
                ].sum()
                evening = milk_data.loc[
                    milk_data["session"] == "Evening", "litres"
                ].sum()

                a, b = st.columns(2)
                a.metric("Morning Milk", f"{morning:.2f} L")
                b.metric("Evening Milk", f"{evening:.2f} L")

                st.dataframe(
                    milk_data,
                    width="stretch",
                    hide_index=True
                )
            else:
                st.info("No milk records available.")

            st.divider()
            st.subheader("🌾 Feed History")

            feed_data = df(
                """SELECT record_date, feed_type, quantity,
                          unit, cost, notes
                   FROM feed
                   WHERE animal_id=?
                   ORDER BY record_date DESC, id DESC""",
                (selected_id,)
            )

            if not feed_data.empty:
                st.dataframe(
                    feed_data,
                    width="stretch",
                    hide_index=True
                )
            else:
                st.info("No individual feed records available.")

            st.divider()
            st.subheader("💉 Health & Vaccination History")

            health_data = df(
                """SELECT record_date, record_type, description,
                          next_due_date, cost
                   FROM health
                   WHERE animal_id=?
                   ORDER BY record_date DESC""",
                (selected_id,)
            )

            if not health_data.empty:
                st.dataframe(
                    health_data,
                    width="stretch",
                    hide_index=True
                )
            else:
                st.info("No health records available.")

            st.divider()
            st.subheader("📥 Download Animal Records")

            download_csv(
                milk_data,
                f"{selected_id}_milk_records.csv",
                "Download Milk History"
            )
            download_csv(
                feed_data,
                f"{selected_id}_feed_records.csv",
                "Download Feed History"
            )
            download_csv(
                health_data,
                f"{selected_id}_health_records.csv",
                "Download Health History"
            )

            total_feed_cost = (
                float(feed_data["cost"].sum())
                if not feed_data.empty else 0
            )

            if not feed_data.empty:
                feed_summary = feed_data.groupby("unit")["quantity"].sum()
                feed_summary_text = ", ".join(
                    f"{quantity:.2f} {unit}"
                    for unit, quantity in feed_summary.items()
                )
            else:
                feed_summary_text = "No records"

            st.divider()
            st.subheader("📊 Animal Performance")

            a, b, c = st.columns(3)
            a.metric("Total Milk Produced", f"{total_milk:.2f} L")
            b.metric("Feed by unit", feed_summary_text)
            c.metric("Total Feed Cost", f"₹{total_feed_cost:.2f}")

            st.divider()
            st.subheader("🥛 Quick Milk Entry")

            with st.form("profile_milk_form"):
                milk_date = st.date_input(
                    "Milk Date",
                    value=date.today(),
                    key="profile_milk_date"
                )
                milk_session = st.selectbox(
                    "Session",
                    ["Morning", "Evening"],
                    key="profile_milk_session"
                )
                milk_quantity = st.number_input(
                    "Milk Quantity (Litres)",
                    min_value=0.0,
                    step=0.5,
                    key="profile_milk_quantity"
                )

                save_milk = st.form_submit_button("Save Milk")

                if save_milk:
                    if milk_quantity <= 0:
                        st.error("Enter a valid milk quantity.")
                    else:
                        existing = df(
                            """SELECT id FROM milk
                               WHERE animal_id=?
                                 AND record_date=?
                                 AND session=?""",
                            (
                                selected_id,
                                milk_date.isoformat(),
                                milk_session
                            )
                        )

                        if not existing.empty:
                            st.error(
                                "Milk record already exists for this session."
                            )
                        else:
                            run(
                                """INSERT INTO milk
                                   (animal_id, record_date, session, litres)
                                   VALUES (?, ?, ?, ?)""",
                                (
                                    selected_id,
                                    milk_date.isoformat(),
                                    milk_session,
                                    milk_quantity
                                )
                            )
                            st.success("Milk saved for this animal.")
                            st.rerun()

            st.divider()
            st.subheader("🌾 Quick Feed Entry")

            with st.form("profile_feed_form"):
                feed_date = st.date_input(
                    "Feed Date",
                    value=date.today(),
                    key="profile_feed_date"
                )
                feed_name = st.text_input(
                    "Feed Name",
                    placeholder="Green fodder"
                )
                feed_quantity = st.number_input(
                    "Feed Quantity",
                    min_value=0.0,
                    step=0.5,
                    key="profile_feed_quantity"
                )
                feed_unit = st.selectbox(
                    "Feed Unit",
                    ["kg", "grams", "litres", "bags", "packets"],
                    key="profile_feed_unit"
                )
                feed_cost = st.number_input(
                    "Feed Cost (₹)",
                    min_value=0.0,
                    step=10.0,
                    key="profile_feed_cost"
                )

                save_feed = st.form_submit_button("Save Feed")

                if save_feed:
                    if not feed_name.strip() or feed_quantity <= 0:
                        st.error("Enter a feed name and valid quantity.")
                    else:
                        run(
                            """INSERT INTO feed
                               (record_date, animal_id, feed_type,
                                quantity, unit, cost, notes)
                               VALUES (?, ?, ?, ?, ?, ?, ?)""",
                            (
                                feed_date.isoformat(),
                                selected_id,
                                feed_name.strip(),
                                feed_quantity,
                                feed_unit,
                                feed_cost,
                                "Added through animal profile"
                            )
                        )
                        st.success("Feed saved for this animal.")
                        st.rerun()

            st.divider()
            st.subheader("🥛 Milk Production History")
            st.dataframe(milk_data,width="stretch")

            st.subheader("🌾 Feed Consumption History")
            st.dataframe(feed_data, width="stretch")

            st.subheader("💉 Health and Vaccination History")
            st.dataframe(health_data, width="stretch")

            if not health_data.empty:
                st.subheader("Upcoming Health Follow-ups")
                upcoming = health_data[
                    health_data["next_due_date"].notna()
                    & (
                        health_data["next_due_date"]
                        >= date.today().isoformat()
                    )
                ]
                st.dataframe(upcoming, width="stretch")
        else:
            st.error("Animal profile not found.")

st.sidebar.divider()
st.sidebar.caption(
    "Dairy Management System | Python • Streamlit • Pandas • SQLite"
)
