from app import app
from models import db, Post, Officer

with app.app_context():

    # Posts
    constable = Post(post_name="Constable")
    head_constable = Post(post_name="Head Constable")
    si = Post(post_name="Sub Inspector")
    inspector = Post(post_name="Inspector")
    acp = Post(post_name="ACP")

    db.session.add_all([
        constable,
        head_constable,
        si,
        inspector,
        acp
    ])

    db.session.commit()

    # Officers
    officer1 = Officer(
        officer_id=101,
        name="Rahul Patel",
        password="test123",
        post_id=constable.post_id
    )

    officer2 = Officer(
        officer_id=102,
        name="Amit Shah",
        password="test123",
        post_id=si.post_id
    )

    officer3 = Officer(
        officer_id=103,
        name="Meera Singh",
        password="test123",
        post_id=inspector.post_id
    )

    db.session.add_all([
        officer1,
        officer2,
        officer3
    ])

    db.session.commit()

    print("Dummy data inserted successfully!")