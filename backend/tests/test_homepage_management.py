"""Pytest suite for MarketHub Public Storefront Homepage API."""

import os
import sys
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.db.session import Base
from app.models.user import User
from app.models.product import Category, Product
from app.services.homepage_service import init_homepage_sections
from app.api.routes.homepage import get_public_homepage


@pytest.fixture(scope="module")
def db_engine():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="module")
def db_session(db_engine):
    connection = db_engine.connect()
    Session = sessionmaker(bind=connection)
    session = Session()

    # Seed Admin, Buyer, and Seller users
    admin = User(
        id=1,
        email="admin@markethub.com",
        name="MarketHub Administrator",
        role="ADMIN",
        account_status="ACTIVE",
    )
    buyer = User(
        id=2,
        email="buyer@markethub.com",
        name="Test Buyer",
        role="BUYER",
        account_status="ACTIVE",
    )
    seller = User(
        id=3,
        email="seller@markethub.com",
        name="Test Seller",
        role="SELLER",
        account_status="ACTIVE",
    )
    session.add_all([admin, buyer, seller])
    session.commit()

    # Seed category & product
    cat = Category(id=1, name="Electronics", slug="electronics")
    session.add(cat)
    session.commit()

    prod = Product(
        id=1,
        name="Wireless Headphones",
        price=1999,
        stock_quantity=25,
        category_id=cat.id,
        seller_id=seller.id,
        is_active=True,
        moderation_status="APPROVED",
    )
    session.add(prod)
    session.commit()

    # Seed default homepage sections
    init_homepage_sections(session)
    session.commit()

    yield session

    session.close()
    connection.close()


def test_public_homepage_endpoint(db_session):
    """Test live public endpoint returns published sections sorted by display_order."""
    res = get_public_homepage(db=db_session)
    assert res is not None
    assert res.is_published is True
    assert res.has_unpublished_changes is False

    sections = res.sections
    assert len(sections) > 0
    orders = [s.display_order for s in sections]
    assert orders == sorted(orders)

    for sec in sections:
        assert sec.is_enabled is True
