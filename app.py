import os
import secrets
import shutil
from pathlib import Path

from flask import Flask, abort, flash, redirect, render_template, request, session
from sqlalchemy import Column, Index, Integer, String, create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Session
from werkzeug.security import check_password_hash, generate_password_hash


class Base(DeclarativeBase):
    pass


class Admin(Base):
    __tablename__ = "admins"
    username = Column(String, primary_key=True)
    password = Column(String)


class Reservation(Base):
    __tablename__ = "reservations"
    id = Column(Integer, primary_key=True)
    passengerName = Column(String)
    seatRow = Column(Integer)
    seatColumn = Column(Integer)
    eTicketNumber = Column(String)

    @property
    def price(self):
        return PRICES[self.seatRow][self.seatColumn]


def get_cost_matrix():
    cost_matrix = [[100, 75, 50, 100] for row in range(12)]
    return cost_matrix


PRICES = get_cost_matrix()
seat_index = Index("unique_seat", Reservation.seatRow, Reservation.seatColumn, unique=True)
ticket_index = Index("unique_ticket", Reservation.eTicketNumber, unique=True)


def create_app(folder=None):
    app = Flask(__name__, template_folder=".")
    app.config.update(SECRET_KEY=os.getenv("SECRET_KEY") or secrets.token_hex(32),
                      SESSION_COOKIE_SAMESITE="Lax")
    root = Path(app.root_path)
    directory = Path(folder or root / "data")
    directory.mkdir(exist_ok=True, parents=True)
    path = directory / "reservations.db"
    if not path.exists():
        if (root / "reservations.db").is_file():
            shutil.copyfile(root / "reservations.db", path)
        elif not os.getenv("ADMIN_PASSWORD"):
            raise RuntimeError("Supply the course database or set ADMIN_PASSWORD for an empty bus.")
    engine = create_engine(f"sqlite:///{path}")
    Base.metadata.create_all(engine)
    for index in (seat_index, ticket_index):
        index.create(engine, checkfirst=True)
    with Session(engine) as db:
        admins = db.scalars(select(Admin)).all()
        for admin in admins:
            if not admin.password.startswith(("scrypt:", "pbkdf2:")):
                admin.password = generate_password_hash(admin.password)
        if not admins and os.getenv("ADMIN_PASSWORD"):
            db.add(Admin(username="admin", password=generate_password_hash(os.environ["ADMIN_PASSWORD"])))
        db.commit()

    @app.before_request
    def protect():
        session.setdefault("token", secrets.token_hex(24))
        if request.method == "POST" and request.form.get("token") != session["token"]:
            abort(400, "Form expired. Return to the main menu.")

    @app.after_request
    def private(response):
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/")
    def menu():
        return render_template("trip.html", page="menu")

    def chart(page):
        with Session(engine) as db:
            records = db.scalars(select(Reservation).order_by(
                Reservation.seatRow, Reservation.seatColumn)).all()
            taken = {(r.seatRow, r.seatColumn) for r in records}
            return render_template("trip.html", page=page, taken=taken, prices=PRICES,
                                   records=records, total=sum(r.price for r in records))

    @app.route("/reserve", methods=["GET", "POST"])
    def reserve():
        if request.method == "POST":
            names = [request.form.get(k, "").strip() for k in ("first", "last")]
            row = request.form.get("row", 0, type=int)
            col = request.form.get("col", 0, type=int)
            if not all(1 <= len(n) <= 60 for n in names):
                flash("Enter both names, up to 60 characters each.")
            elif not (1 <= row <= 12 and 1 <= col <= 4):
                flash("Choose a row from 1 to 12 and a column from 1 to 4.")
            else:
                code = secrets.token_hex(6).upper()
                with Session(engine) as db:
                    db.add(Reservation(passengerName=" ".join(names), seatRow=row-1,
                                       seatColumn=col-1, eTicketNumber=code))
                    try:
                        db.commit()
                    except IntegrityError:
                        db.rollback()
                        flash("That seat is already reserved. Choose another seat.")
                    else:
                        session["receipt"] = code
                        return redirect("/ticket")
        return chart("reserve")

    @app.get("/ticket")
    def ticket():
        with Session(engine) as db:
            record = db.scalar(select(Reservation).filter_by(eTicketNumber=session.get("receipt")))
            if not record:
                return redirect("/")
            return render_template("trip.html", page="ticket", r=record)

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            with Session(engine) as db:
                admin = db.get(Admin, request.form.get("username", "").strip())
                if admin and check_password_hash(admin.password, request.form.get("password", "")):
                    session.clear()
                    session["admin"] = admin.username
                    return redirect("/admin")
            flash("Incorrect username or password.")
        return render_template("trip.html", page="login")

    @app.get("/admin")
    def dashboard():
        return chart("admin") if session.get("admin") else redirect("/login")

    @app.post("/delete/<int:number>")
    def delete(number):
        if not session.get("admin"):
            return redirect("/login")
        with Session(engine) as db:
            record = db.get(Reservation, number)
            if record:
                db.delete(record)
                db.commit()
                flash("Reservation removed.")
        return redirect("/admin")

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect("/")

    return app


if __name__ == "__main__":
    create_app().run(port=5050)
