from __future__ import annotations
from .common import SentenceTransformer, faiss, np

# CELL 10. 청킹 임베딩 모델 생성

def create_model():
    # 호출할 때마다 새 모델 객체를 만들어 반환한다.
    # (앞서 본 서버 셀의 _build_pipeline()이 이 함수를 불러 전역 model로 저장하고,
    #  청킹·임베딩·질문 검색에 같은 모델 하나를 공유한다)
    return SentenceTransformer(
        "BAAI/bge-m3",                        # 다국어(한국어 포함)를 지원하는 임베딩 모델. 출력 벡터는 1024차원
        model_kwargs={"torch_dtype": "float16"},   # 가중치를 FP16(16비트 실수)으로 불러와 GPU 메모리를 절반 정도로 줄이고 속도를 높임
    )

# CELL 12. ChunkEmbedder — 청크를 임베딩·벡터 스토어로 변환
#
# *** 의존성 ***
# (CELL 11. ArticleChunker: get_model())
# model 중복 생성 방지
#
# - class ChunkEmbedder
#   ➔ 청크 목록으로부터 임베딩 배열과 FAISS 벡터 스토어를 만듭니다.
#   ➔ 외부에서는 embed()를 호출해 결과를 받습니다.
#
# - __init__(self, model, model_name="BAAI/bge-m3", batch_size=16)
#   ➔ 사용할 모델, 저장할 모델 이름, 임베딩 배치 크기를 보관합니다.
#   ➔ __model: 청크를 임베딩하는 모델입니다.
#   ➔ __model_name: 벡터 스토어에 기록할 모델 이름입니다.
#   ➔ __batch_size: 한 번에 임베딩할 청크 수입니다.
#
# - embed(self, chunks)
#   ➔ 청크 본문에 기사 제목 접두어를 붙여 임베딩 입력을 만듭니다.
#   ➔ 모델 출력을 float32로 변환하고 L2 정규화를 적용합니다.
#   ➔ 내적 기반 IndexFlatIP 인덱스를 생성하고 학습한 뒤 벡터를 추가합니다.
#   ➔ 임베딩 배열과 vector_store를 함께 반환합니다.
#   ➔ 임베딩 행, 인덱스 위치, 청크 목록의 순서를 동일하게 유지합니다.
#   ➔ vector_store에는 index, chunks, embedding_model, chunk_ids가 들어갑니다.
#
# embed() 흐름 요약
#   청크 → "기사제목 + 본문" 텍스트로 변환 → 임베딩 → float32 → L2 정규화
#   → 내적(IP) 인덱스에 추가 → (임베딩 배열, vector_store) 반환
#

class ChunkEmbedder:
    """공개 인터페이스: embed(chunks) -> (embeddings, vector_store)."""

    def __init__(self, model, model_name="BAAI/bge-m3", batch_size=16):
        # 모델과 설정을 객체 내부에 보관하고 다른 파트의 전역 변수를 읽지 않습니다.
        # (이름 앞의 __ 때문에 클래스 밖에서는 직접 접근하기 어려운 '비공개' 속성)
        self.__model = model                # 임베딩 모델 (SentenceTransformer 형태)
        self.__model_name = model_name      # 저장본에 기록할 모델 이름 (나중에 모델 불일치 검사에 사용)
        self.__batch_size = batch_size      # 한 번에 모델에 넣을 청크 수 (GPU 메모리와 속도의 균형)

    def embed(self, chunks):
        # 추상화: 호출자는 정규화·FAISS 인덱스 생성 과정을 직접 실행하지 않습니다.
        # 제목 접두어 형식은 청킹에서 토큰 수를 계산한 형식과 같습니다.
        # (임베딩할 때와 토큰 수를 셀 때 같은 형식을 써야 청크 길이가 모델 입력 한도를 넘지 않음)
        # 제목이 없으면 빈 문자열이 들어가며, 제목을 본문 앞에 붙여 청크가 어느 기사 내용인지 모델이 알 수 있게 함
        texts = [
            f"기사제목: {c['metadata'].get('title') or ''}\n본문내용: {c['text']}"
            for c in chunks
        ]

        # 임베딩 벡터의 차원 수 (BGE-M3는 1024차원)
        dimension = self.__model.get_sentence_embedding_dimension()
        # 청크가 없을 때를 대비한 빈 배열 (0행 × dimension열)
        embeddings = np.empty((0, dimension), dtype="float32")

        # 내적(Inner Product) 기반 인덱스. 벡터를 L2 정규화하면 내적 = 코사인 유사도.
        # IndexFlatIP는 벡터를 압축 없이 그대로 저장해 모든 벡터와 비교하는 정확 검색 방식입니다.
        index = faiss.IndexFlatIP(dimension)

        if texts:
            # 모델 출력 → float32 변환 → L2 정규화 → 인덱스 추가
            embeddings = self.__model.encode(
                texts,
                batch_size=self.__batch_size,   # 배치 단위로 나눠 임베딩
                show_progress_bar=True,         # 진행 막대 표시
                convert_to_numpy=True,          # torch 텐서가 아니라 numpy 배열로 받기
            ).astype("float32")                 # FAISS는 float32를 요구 (모델이 FP16으로 내보내도 변환)

            faiss.normalize_L2(embeddings)      # 벡터 길이를 1로 맞춤 (제자리 수정)
            index.add(embeddings)               # 인덱스에 벡터 추가 (i번째 행 = 인덱스 i번 위치)

        # 출력 계약: embeddings의 i번째 행과 chunks의 i번째 항목이 대응합니다.
        vector_store = {
            "index": index,                                  # FAISS 인덱스 (검색용)
            "chunks": list(chunks),                          # 청크 목록 복사본 (인덱스와 같은 순서)
            "embedding_model": self.__model_name,            # 사용한 모델 이름
            "chunk_ids": [c["chunk_id"] for c in chunks],    # 청크 ID 순서 (무결성 검사용)
        }
        return embeddings, vector_store
