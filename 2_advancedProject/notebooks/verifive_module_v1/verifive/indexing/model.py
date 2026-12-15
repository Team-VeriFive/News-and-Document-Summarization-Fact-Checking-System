"""임베딩 모델 생성과 모델 정보 읽기. 노트북 CELL 10(create_model), CELL 11·12의 read_model()."""
from __future__ import annotations

from ..settings import ModelProfile


def create_model():
    """호출할 때마다 새 임베딩 모델 객체를 만들어 반환한다.
    조립 파일(app.py)이 한 번 불러, 청킹·임베딩·질문 검색에 같은 모델 하나를 공유한다."""
    from sentence_transformers import SentenceTransformer   # GPU 환경에서만 필요하므로 호출할 때 불러온다

    return SentenceTransformer(
        "BAAI/bge-m3",                             # 다국어(한국어 포함)를 지원하는 임베딩 모델. 출력 벡터는 1024차원
        model_kwargs={"torch_dtype": "float16"},   # 가중치를 FP16으로 불러와 GPU 메모리를 절반 정도로 줄이고 속도를 높임
    )


def model_name(model):
    """모델 이름 (Hugging Face 저장소 이름)."""
    return model[0].auto_model.config._name_or_path


def read_model_profile(model) -> ModelProfile:
    """모델에서 고유값을 읽는다. 모델 생성 직후 한 번 호출한다.
    노트북의 ChunkConfig.read_model(), EmbeddingConfig.read_model()이 ClassVar에 채우던 값과 같다."""
    return ModelProfile(
        model_name=model_name(model),
        weight_dtype=str(next(model.parameters()).dtype).replace("torch.", ""),
        tokenizer_name=model.tokenizer.name_or_path,
        max_tokens=model.max_seq_length,
        dimension=model.get_sentence_embedding_dimension(),
    )
