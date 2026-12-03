FROM python:3.8.20-slim-bookworm@sha256:1d52838af602b4b5a831beb13a0e4d073280665ea7be7f69ce2382f29c5a613f
RUN pip install --no-cache-dir tensorflow-cpu==2.9.0 keras==2.9.0 numpy==1.23.5 scipy==1.10.1 protobuf==3.19.6 matplotlib==3.7.5
ENV TF_CPP_MIN_LOG_LEVEL=2 OMP_NUM_THREADS=2 TF_NUM_INTRAOP_THREADS=2 TF_NUM_INTEROP_THREADS=1 PYTHONDONTWRITEBYTECODE=1
