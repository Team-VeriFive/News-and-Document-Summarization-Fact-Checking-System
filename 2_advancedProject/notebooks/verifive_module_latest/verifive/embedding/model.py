# CELL 10. 청킹 임베딩 모델 생성
from sentence_transformers import SentenceTransformer   # 임베딩 모델 로딩

def create_model():
    # 호출할 때마다 새 모델 객체를 만들어 반환한다.
    # (앞서 본 서버 셀의 _build_pipeline()이 이 함수를 불러 전역 model로 저장하고,
    #  청킹·임베딩·질문 검색에 같은 모델 하나를 공유한다)
    return SentenceTransformer(
        "BAAI/bge-m3",                        # 다국어(한국어 포함)를 지원하는 임베딩 모델. 출력 벡터는 1024차원
        model_kwargs={"torch_dtype": "float16"},   # 가중치를 FP16(16비트 실수)으로 불러와 GPU 메모리를 절반 정도로 줄이고 속도를 높임
    )
