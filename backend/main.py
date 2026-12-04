from fastapi import FastAPI, HTTPException, Query

from data_processing import (
    CATEGORY_LABELS,   #업종
    MAP_CATEGORIES,  #searchMap 카테고리
    SUB_INDUSTRIES,  # 세부업종
    load_and_prepare_data,
)
from recommend import WEIGHTS, calculate_recommendations, resolve_sub_industry

app = FastAPI(
    title="춘천 행정동 창업 입지 추천 API",
    description="춘천시 행정동별 인구·1인 가구·실제 세부 업종별 점포 데이터를 활용한 추천 API",
    version="2.0.0",
)


@app.get("/")
def root():
    return {
        "message": "춘천 행정동 창업 입지 추천 API",
        "available_industries": CATEGORY_LABELS,
        "map_categories": MAP_CATEGORIES,
        "docs": "/docs",
    }


@app.get("/industries")
def get_industries(): #업종
    return {
        "industries": [
            {
                "code": code,
                "name": name,
                "subs": SUB_INDUSTRIES[code],
            }
            for code, name in CATEGORY_LABELS.items()
        ]
    }


@app.get("/categories")
def get_categories():
    """이전 프론트 코드와의 호환을 위한 상위 업종 목록."""
    return {"categories": [{"code": code, "name": name} for code, name in CATEGORY_LABELS.items()]}


@app.get("/stores/count")
def get_store_count(admin_dong: str = Query(..., min_length=1)):
    """지도용 동별 점포 수. 4개 업종(베이커리 포함)의 합계를 total로 반환."""
    try:
        data = load_and_prepare_data()
        matched = data[data["admin_dong"] == admin_dong.strip()]
        if matched.empty:
            raise HTTPException(status_code=404, detail=f"행정동을 찾을 수 없습니다: {admin_dong}")
        row = matched.iloc[0]
        categories = [{"category": category, "count": int(row[category])} for category in MAP_CATEGORIES]
        return {
            "admin_dong": admin_dong.strip(),
            "total": sum(item["count"] for item in categories),
            "categories": categories,
        }
    except HTTPException:
        raise
    except FileNotFoundError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"점포 수 조회 중 오류: {e}")


@app.get("/recommend")
def recommend(
    industry: str | None = Query(None, description="FOOD, CAFE, PUB"),
    sub_industry: str | None = Query(None, description="실제 CSV category_small_code"),
    top_n: int = Query(0, ge=0, le=25, description="0이면 전체 행정구역 반환"),
    # 구버전 API 호출 호환용. 신규 프론트에서는 industry/sub_industry 사용.
    category: str | None = Query(None, description="구버전 호환용: restaurant, cafe, pub"),
):
    try:
        if sub_industry is None:
            if category:
                legacy = {"restaurant": "I20101", "cafe": "I21201", "pub": "I21104"}
                if category not in legacy:
                    raise ValueError("구버전 category는 restaurant, cafe, pub만 지원합니다.")
                sub_industry = legacy[category]
            else:
                sub_industry = "I21201"

        sub_info = resolve_sub_industry(sub_industry)
        if industry and industry != sub_info["industry_code"]:
            raise ValueError(
                f"industry={industry}와 sub_industry={sub_industry}의 상위 업종이 일치하지 않습니다."
            )

        recommendations = calculate_recommendations(sub_industry=sub_industry, top_n=top_n)
        return {
            "region": "춘천시",
            "boundary_unit": "행정구역",
            "industry": sub_info["industry_code"],
            "industry_name": CATEGORY_LABELS[sub_info["industry_code"]],
            "sub_industry": sub_info["code"],
            "sub_industry_name": sub_info["name"],
            "weights": {
                "population": WEIGHTS["population_score"],
                "single_households": WEIGHTS["single_household_score"],
                "competition": WEIGHTS["competition_score"],
                "related_store_distribution": WEIGHTS["related_store_score"],
                "time_population": WEIGHTS["time_population_score"],
            },
            "data_note": (
                "추천 분석은 식당·간이음식, 카페, 일반주점의 실제 CSV 소분류를 사용합니다. "
                "지도 점포 수는 베이커리·떡·디저트를 포함한 4개 업종 합계입니다. "
                "인구 기준일은 2026-07-01, 1인 가구 기준연도는 2025년입니다. "
                "시간대별 생활인구는 2026-01-01~2026-09-30 자료를 사용하며 업종별 시간대는 기획 기준입니다. "
                "점수는 춘천시 내 상대 비교이며 실제 매출이나 수요를 직접 나타내지 않습니다."
            ),
            "recommendations": recommendations,
        }
    
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except FileNotFoundError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"추천 계산 중 오류: {e}")
