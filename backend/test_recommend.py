import pandas as pd
import pytest

from recommend import calculate_recommendations, get_category_column


def sample_data():
    return pd.DataFrame([
        {
            "admin_dong": "동A",
            "population": 10000,
            "single_households": 3000,
            "식당·간이음식": 10,
            "카페": 2,
            "일반주점": 1,
            "베이커리·떡·디저트": 1,
        },
        {
            "admin_dong": "동B",
            "population": 20000,
            "single_households": 5000,
            "식당·간이음식": 30,
            "카페": 20,
            "일반주점": 5,
            "베이커리·떡·디저트": 4,
        },
        {
            "admin_dong": "동C",
            "population": 15000,
            "single_households": 4000,
            "식당·간이음식": 15,
            "카페": 8,
            "일반주점": 2,
            "베이커리·떡·디저트": 2,
        },
    ])


def test_category_mapping():
    assert get_category_column("bakery") == "베이커리·떡·디저트"
    assert get_category_column("카페") == "카페"


def test_recommendation_top_n():
    result = calculate_recommendations(
        category="cafe", top_n=2, data=sample_data()
    )
    assert len(result) == 2
    assert result[0]["rank"] == 1
    assert result[1]["rank"] == 2
    assert result[0]["score"] >= result[1]["score"]


def test_bakery_category_works():
    result = calculate_recommendations(
        category="bakery", top_n=3, data=sample_data()
    )
    assert len(result) == 3
    assert all(x["selected_category"] == "베이커리·떡·디저트" for x in result)


def test_invalid_top_n():
    with pytest.raises(ValueError):
        calculate_recommendations(
            category="cafe", top_n=8, data=sample_data()
        )
