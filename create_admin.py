"""Create the first LocalGuessr administrator from the terminal."""

from getpass import getpass

from werkzeug.security import generate_password_hash
from app.models.database import Database
from app.utils.security import valid_email, password_problem


def main():
    print("\n=== LocalGuessr Admin Setup ===\n")

    name = input("Admin name: ").strip()
    email = input("Admin email: ").strip().lower()

    if not name or len(name) > 100:
        print("Invalid name. It must contain 1–100 characters.")
        return

    if not valid_email(email):
        print("Invalid email address.")
        return

    password = getpass("Admin password: ")
    confirmation = getpass("Confirm password: ")

    problem = password_problem(password)
    if problem:
        print(problem)
        return

    if password != confirmation:
        print("Passwords do not match.")
        return

    db = Database()

    try:
        existing = db.fetch_one(
            "SELECT id FROM users WHERE email = %s", (email,)
        )

        if existing:
            print("An account with this email already exists.")
            print("No account or role was changed.")
            return

        db.insert(
            """
            INSERT INTO users (name, email, password, role, avatar_emoji)
            VALUES (%s, %s, %s, 'admin', %s)
            """,
            (name, email, generate_password_hash(password), "🛠️"),
        )

        print("\nAdministrator account created successfully!")
        print("You can now log in using this email and password.")

    finally:
        db.close()


if __name__ == "__main__":
    main()
