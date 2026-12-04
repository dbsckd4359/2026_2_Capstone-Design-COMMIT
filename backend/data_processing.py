from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"


def _resolve_data_file(filename: str) -> Path:
    """data/ 폴더를 우선 사용하고, 같은 폴더에 둔 경우도 지원한다."""
    candidates = [DATA_DIR / filename, BASE_DIR / filename]
    for path in candidates:
        if path.exists():
            return path
    return candidates[0]


STORE_FILE = _resolve_data_file("stores_chuncheon_food_clean.csv")
DEMOGRAPHIC_FILE = _resolve_data_file("area_demographics_latest.csv")
TIME_POPULATION_FILE = _resolve_data_file("연도별 행정동별 일간 시간대 생활인구 수.csv")

# 2026년 생활인구 분석 시간대(기획 기준)
INDUSTRY_TIME_WINDOWS = {
    "FOOD": [11, 12, 13, 17, 18, 19, 20],
    "CAFE": list(range(9, 18)),
    "PUB": list(range(17, 24)),
    "BAKERY": list(range(8, 18)),
}

# 창업 추천 분석에 사용하는 3개 상위 업종
RECOMMENDATION_CATEGORIES = [
    "식당·간이음식",
    "카페",
    "일반주점",
]

# 지도에 표시할 업종별 점포 수에는 베이커리도 포함한다.
MAP_CATEGORIES = RECOMMENDATION_CATEGORIES + ["베이커리·떡·디저트"]

# 기존 코드와의 호환을 위해 TARGET_CATEGORIES는 추천 분석 대상 3개를 가리킨다.
TARGET_CATEGORIES = RECOMMENDATION_CATEGORIES

CATEGORY_LABELS = {
    "FOOD": "식당·간이음식",
    "CAFE": "카페",
    "PUB": "일반주점",
}

# 실제 CSV의 category_small_code / category_small_name을 그대로 사용한다.
# 프론트엔드에서는 아래 code를 sub_industry 파라미터로 전달한다.
SUB_INDUSTRIES = {
    "FOOD": [
        {"code": "I20101", "name": "백반/한정식"},
        {"code": "I20102", "name": "국/탕/찌개류"},
        {"code": "I20103", "name": "족발/보쌈"},
        {"code": "I20104", "name": "전/부침개"},
        {"code": "I20105", "name": "국수/칼국수"},
        {"code": "I20106", "name": "냉면/밀면"},
        {"code": "I20107", "name": "돼지고기 구이/찜"},
        {"code": "I20108", "name": "소고기 구이/찜"},
        {"code": "I20109", "name": "곱창 전골/구이"},
        {"code": "I20110", "name": "닭/오리고기 구이/찜"},
        {"code": "I20111", "name": "횟집"},
        {"code": "I20112", "name": "해산물 구이/찜"},
        {"code": "I20113", "name": "복 요리 전문"},
        {"code": "I20199", "name": "기타 한식 음식점"},
        {"code": "I20201", "name": "중국집"},
        {"code": "I20202", "name": "마라탕/훠궈"},
        {"code": "I20301", "name": "일식 회/초밥"},
        {"code": "I20302", "name": "일식 카레/돈가스/덮밥"},
        {"code": "I20303", "name": "일식 면 요리"},
        {"code": "I20399", "name": "기타 일식 음식점"},
        {"code": "I20401", "name": "경양식"},
        {"code": "I20402", "name": "파스타/스테이크"},
        {"code": "I20499", "name": "기타 서양식 음식점"},
        {"code": "I20501", "name": "베트남식 전문"},
        {"code": "I20599", "name": "기타 동남아식 전문"},
        {"code": "I20702", "name": "뷔페"},
        {"code": "I21003", "name": "피자"},
        {"code": "I21004", "name": "버거"},
        {"code": "I21005", "name": "토스트/샌드위치/샐러드"},
        {"code": "I21006", "name": "치킨"},
        {"code": "I21007", "name": "김밥/만두/분식"},
        {"code": "I21099", "name": "그 외 기타 간이 음식점"},
    ],
    "CAFE": [
        {"code": "I21201", "name": "카페"},
    ],
    "PUB": [
        {"code": "I21103", "name": "생맥주 전문"},
        {"code": "I21104", "name": "요리 주점"},
    ],
}

SUB_INDUSTRY_LOOKUP = {
    item["code"]: {**item, "industry_code": industry_code}
    for industry_code, items in SUB_INDUSTRIES.items()
    for item in items
}


def load_and_prepare_data():
    """CSV를 읽어 행정동별 상위 업종 및 실제 소분류 점포 수를 만든다."""
    if not STORE_FILE.exists():
        raise FileNotFoundError(f"점포 데이터 파일을 찾을 수 없습니다: {STORE_FILE}")
    if not DEMOGRAPHIC_FILE.exists():
        raise FileNotFoundError(f"인구 데이터 파일을 찾을 수 없습니다: {DEMOGRAPHIC_FILE}")
    if not TIME_POPULATION_FILE.exists():
        raise FileNotFoundError(f"시간대별 생활인구 데이터 파일을 찾을 수 없습니다: {TIME_POPULATION_FILE}")

    stores = pd.read_csv(STORE_FILE, encoding="utf-8-sig")
    demographics = pd.read_csv(DEMOGRAPHIC_FILE, encoding="utf-8-sig")

    required_store_cols = {
        "store_id", "analysis_group", "admin_dong_name_normalized",
        "category_small_code", "category_small_name",
    }
    required_demo_cols = {"admin_dong", "population_total", "single_person_households"}

    missing_store = required_store_cols - set(stores.columns)
    missing_demo = required_demo_cols - set(demographics.columns)
    if missing_store:
        raise ValueError(f"점포 데이터 필수 컬럼 누락: {sorted(missing_store)}")
    if missing_demo:
        raise ValueError(f"인구 데이터 필수 컬럼 누락: {sorted(missing_demo)}")

    # 추천 3개 업종 + 지도 집계용 베이커리까지 총 4개만 사용한다.
    stores = stores[stores["analysis_group"].isin(MAP_CATEGORIES)].copy()
    stores = stores.drop_duplicates(subset=["store_id"])
    stores["admin_dong"] = stores["admin_dong_name_normalized"].astype(str).str.strip()
    stores["category_small_code"] = stores["category_small_code"].astype(str).str.strip()

    # 행정동별 상위 업종 점포 수(지도 및 추천의 관련 업종 계산에 사용)
    broad_counts = (
        stores.groupby(["admin_dong", "analysis_group"])
        .size().unstack(fill_value=0)
    )
    for category in MAP_CATEGORIES:
        if category not in broad_counts.columns:
            broad_counts[category] = 0
    broad_counts = broad_counts[MAP_CATEGORIES]

    # 실제 CSV 소분류 코드별 점포 수(추천의 경쟁도 계산에 사용)
    sub_counts = (
        stores[stores["analysis_group"].isin(RECOMMENDATION_CATEGORIES)]
        .groupby(["admin_dong", "category_small_code"])
        .size().unstack(fill_value=0)
    )
    required_sub_codes = [item["code"] for items in SUB_INDUSTRIES.values() for item in items]
    for code in required_sub_codes:
        if code not in sub_counts.columns:
            sub_counts[code] = 0
    sub_counts = sub_counts[required_sub_codes]
    sub_counts.columns = [f"sub_{code}" for code in sub_counts.columns]

    store_counts = broad_counts.join(sub_counts, how="outer").fillna(0).reset_index()

    demographics = demographics.copy()
    demographics["admin_dong"] = demographics["admin_dong"].astype(str).str.strip()
    for col in ["population_total", "single_person_households"]:
        demographics[col] = pd.to_numeric(demographics[col], errors="coerce")

    if demographics["admin_dong"].duplicated().any():
        duplicates = demographics.loc[demographics["admin_dong"].duplicated(), "admin_dong"].tolist()
        raise ValueError(f"인구 데이터에 중복 행정동이 있습니다: {duplicates}")

    # 2026년 시간대별 생활인구: 업종별 운영 시간대의 평균 생활인구를 계산한다.
    time_population = pd.read_csv(TIME_POPULATION_FILE, encoding="utf-8-sig")
    required_time_cols = {"연도", "행정동명", "시간대", "생활인구"}
    missing_time = required_time_cols - set(time_population.columns)
    if missing_time:
        raise ValueError(f"시간대별 생활인구 데이터 필수 컬럼 누락: {sorted(missing_time)}")

    time_population["연도"] = pd.to_numeric(time_population["연도"], errors="coerce")
    time_population["시간대"] = pd.to_numeric(time_population["시간대"], errors="coerce")
    time_population["생활인구"] = pd.to_numeric(time_population["생활인구"], errors="coerce")
    time_population = time_population[time_population["연도"] == 2026].copy()
    time_population["admin_dong"] = time_population["행정동명"].astype(str).str.strip()

    time_scores = []
    for industry_code, hours in INDUSTRY_TIME_WINDOWS.items():
        selected = time_population[time_population["시간대"].isin(hours)]
        # 선택 시간대의 날짜별/시간대별 생활인구 평균을 행정동 단위로 집계
        agg = selected.groupby("admin_dong")["생활인구"].mean().rename(f"time_population_{industry_code.lower()}")
        time_scores.append(agg)
    time_population_by_dong = pd.concat(time_scores, axis=1).reset_index()

    result = demographics.merge(store_counts, on="admin_dong", how="left", validate="one_to_one")
    result = result.merge(time_population_by_dong, on="admin_dong", how="left", validate="one_to_one")
    count_columns = MAP_CATEGORIES + [f"sub_{code}" for code in required_sub_codes]
    for col in count_columns:
        result[col] = result[col].fillna(0).astype(int)
    time_columns = [f"time_population_{code.lower()}" for code in INDUSTRY_TIME_WINDOWS]
    for col in time_columns:
        result[col] = pd.to_numeric(result[col], errors="coerce").fillna(0)

    result = result.rename(columns={
        "population_total": "population",
        "single_person_households": "single_households",
    })

    if "population_reference_date" not in result.columns:
        result["population_reference_date"] = ""

    return result.sort_values("admin_dong").reset_index(drop=True)
