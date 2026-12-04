import pandas as pd

from export_db import build_index_df


def test_index_columns_and_names():
    df = pd.DataFrame({
        "hs": ["2204211000", "2204211000", "2203000000", "2208909000"],
        "item": ["-", "붉은 포도주", "맥주", "-"],
        "category": ["와인", "와인", "맥주", "기타"],
        "subcategory": ["레드 와인", "레드 와인", "맥주", "기타 주류"],
    })
    out = build_index_df(df)
    assert list(out.columns) == ["HSCODE", "HS단위", "품명", "대구분", "중구분"]
    assert out.HSCODE.tolist() == ["2203000000", "2204211000", "2208909000"]
    assert out.set_index("HSCODE").loc["2204211000", "품명"] == "붉은 포도주"  # '-'는 건너뛴다
    assert out.set_index("HSCODE").loc["2208909000", "품명"] == "-"
    assert out.set_index("HSCODE").loc["2204211000", "HS단위"] == "220421"


if __name__ == "__main__":
    test_index_columns_and_names()
    print("ok")
