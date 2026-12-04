import pandas as pd

from data_processing import (
    CATEGORY_LABELS,
    RECOMMENDATION_CATEGORIES,
    SUB_INDUSTRY_LOOKUP,
    load_and_prepare_data,
)

WEIGHTS = {
    "population_score": 0.25,
    "single_household_score": 0.15,
    "competition_score": 0.25,
    "related_store_score": 0.15,
    "time_population_score": 0.20,
}


def minmax_score(series, higher_is_better=True):
    """값을 0~100점으로 정규화한다. 모든 값이 같으면 중립 점수 50점을 준다."""
    values = pd.to_numeric(series, errors="coerce")
    min_value, max_value = values.min(), values.max()
    if pd.isna(min_value) or pd.isna(max_value) or max_value == min_value:
        return pd.Series(50.0, index=series.index)
    score = (values - min_value) / (max_value - min_value) * 100
    if not higher_is_better:
        score = 100 - score
    return score.fillna(50.0).round(2)


def resolve_sub_industry(sub_industry: str):
    """실제 CSV 소분류 코드 또는 소분류명을 검증하고 메타정보를 반환한다."""
    if sub_industry in SUB_INDUSTRY_LOOKUP:
        return SUB_INDUSTRY_LOOKUP[sub_industry]
    for code, info in SUB_INDUSTRY_LOOKUP.items():
        if sub_industry == info["name"]:
            return {**info, "code": code}
    allowed = ", ".join(f"{code}({info['name']})" for code, info in SUB_INDUSTRY_LOOKUP.items())
    raise ValueError(f"지원하지 않는 세부 업종입니다. 사용 가능 값: {allowed}")


def calculate_recommendations(sub_industry="I21201", top_n=0, data=None):
    """세부 업종별 점포 수와 인구 지표를 이용해 행정동 추천 점수를 계산한다.

    top_n=0이면 전체 행정구역을 반환한다. 경쟁도는 선택 세부 업종 점포 수가
    적을수록 높고, 관련 업종 점포 수는 선택한 상위 업종을 제외한 나머지
    추천 대상 2개 업종(식당·카페·일반주점 중 나머지)의 합으로 계산한다.
    """
    top_n = int(top_n)
    if top_n < 0:
        raise ValueError("top_n은 0 이상의 정수여야 합니다.")

    sub_info = resolve_sub_industry(sub_industry)
    industry_code = sub_info["industry_code"]
    selected_parent = CATEGORY_LABELS[industry_code]
    sub_column = f"sub_{sub_info['code']}"

    df = (load_and_prepare_data() if data is None else data.copy())
    if sub_column not in df.columns:
        raise ValueError(f"데이터에 세부 업종 컬럼이 없습니다: {sub_column}")

    df["population_score"] = minmax_score(df["population"], True)
    df["single_household_score"] = minmax_score(df["single_households"], True)
    df["competition_score"] = minmax_score(df[sub_column], False)

    related_categories = [c for c in RECOMMENDATION_CATEGORIES if c != selected_parent]
    df["related_store_count"] = df[related_categories].sum(axis=1)
    df["related_store_score"] = minmax_score(df["related_store_count"], True)

    # 선택 업종의 상위 카테고리에 맞는 2026년 시간대별 생활인구 지표
    time_population_column = f"time_population_{industry_code.lower()}"
    if time_population_column not in df.columns:
        raise ValueError(f"시간대별 생활인구 컬럼이 없습니다: {time_population_column}")
    df["time_population_score"] = minmax_score(df[time_population_column], True)

    df["score"] = (
        df["population_score"] * WEIGHTS["population_score"]
        + df["single_household_score"] * WEIGHTS["single_household_score"]
        + df["competition_score"] * WEIGHTS["competition_score"]
        + df["related_store_score"] * WEIGHTS["related_store_score"]
        + df["time_population_score"] * WEIGHTS["time_population_score"]
    ).round(2)
    df = df.sort_values(["score", "admin_dong"], ascending=[False, True]).reset_index(drop=True)

    limit = len(df) if top_n == 0 else min(top_n, len(df))
    results = []
    for rank, row in enumerate(df.head(limit).to_dict("records"), start=1):
        reasons = []
        if row["population_score"] >= 70:
            reasons.append("행정동 내 인구 규모가 상대적으로 큽니다.")
        if row["single_household_score"] >= 70:
            reasons.append("1인 가구 규모가 상대적으로 큽니다.")
        if row["competition_score"] >= 70:
            reasons.append(f"{sub_info['name']} 점포 수가 다른 행정동보다 적은 편입니다.")
        elif row["competition_score"] <= 30:
            reasons.append(f"{sub_info['name']} 점포 수가 많아 경쟁 수준을 추가로 검토해야 합니다.")
        if row["related_store_score"] >= 70:
            reasons.append("다른 추천 대상 업종의 점포도 비교적 많이 분포합니다.")
        if row["time_population_score"] >= 70:
            reasons.append("선택 업종의 주요 영업 시간대 생활인구가 상대적으로 많습니다.")
        elif row["time_population_score"] <= 30:
            reasons.append("선택 업종의 주요 영업 시간대 생활인구가 상대적으로 적은 편입니다.")
        if not reasons:
            reasons.append("다섯 가지 평가 지표를 종합한 상대 점수 기준으로 선정되었습니다.")

        results.append({
            "rank": rank,
            "admin_dong": row["admin_dong"],
            "score": float(row["score"]),
            "population": int(row["population"]),
            "single_households": int(row["single_households"]),
            "industry": selected_parent,
            "sub_industry": sub_info["name"],
            "selected_category": sub_info["name"],
            "selected_category_store_count": int(row[sub_column]),
            "related_store_count": int(row["related_store_count"]),
            "population_score": float(row["population_score"]),
            "single_household_score": float(row["single_household_score"]),
            "competition_score": float(row["competition_score"]),
            "related_store_score": float(row["related_store_score"]),
            "time_population": float(row[time_population_column]),
            "time_population_score": float(row["time_population_score"]),
            "reasons": reasons,
        })
    return results


if __name__ == "__main__":
    for industry_code, label in CATEGORY_LABELS.items():
        print(f"\n===== {label} 세부 업종별 추천 확인 =====")
        for sub in __import__("data_processing").SUB_INDUSTRIES[industry_code][:2]:
            items = calculate_recommendations(sub["code"], top_n=5)
            print(f"{sub['name']}: " + ", ".join(x["admin_dong"] for x in items))
