import argparse
from getpass import getpass

from pydantic import TypeAdapter, EmailStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from .auth import passwords
from .db import engine
from .models import Organization, User


def main():
    parser = argparse.ArgumentParser(description="Create an organization and its first administrator")
    parser.add_argument("--organization", required=True)
    parser.add_argument("--email", required=True)
    args = parser.parse_args()
    organization = args.organization.strip()
    email = TypeAdapter(EmailStr).validate_python(args.email).lower()
    if not 1 <= len(organization) <= 160 or len(email) > 254:
        parser.error("Invalid organization name or email length")
    password = getpass("Password (12–128 characters): ")
    if not 12 <= len(password) <= 128 or password != getpass("Confirm password: "):
        parser.error("Invalid password length or confirmation")
    with Session(engine) as db, db.begin():
        if db.scalar(select(User.id).where(User.email == email)):
            parser.error("An account with this email already exists")
        org = Organization(name=organization)
        db.add(org)
        db.flush()
        db.add(User(organization_id=org.id, email=email, password_hash=passwords.hash(password), role="admin"))
    print("Administrator created.")


if __name__ == "__main__":
    main()
