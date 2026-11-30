# NumBAT Studio dataset factory: Ubuntu + NumBAT (built from vendor/NumBAT) + runner.
# Build from the repository root:
#   docker build -f dataset/Dockerfile -t numbat-dataset .
FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
      python3 python3-dev python3-venv python3-pip gfortran gcc g++ make meson ninja-build pkg-config \
      gmsh libopenblas-dev liblapack-dev libarpack2-dev libsuitesparse-dev git ca-certificates \
    && rm -rf /var/lib/apt/lists/*
RUN python3 -m venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH
RUN pip install --no-cache-dir numpy scipy matplotlib pydantic fastapi psutil pandas pyarrow pytest httpx
WORKDIR /work
COPY backend backend
COPY vendor vendor
COPY dataset dataset
COPY calibration calibration
# Build NumBAT's Fortran/C core for Linux (meson, gcc)
RUN cd vendor/NumBAT/backend/fortran && rm -rf build_gcc && make gcc
# One BLAS thread per solve: parallelism comes from running many solves at once.
ENV OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg PYTHONUNBUFFERED=1
# Self-test: the backend test suite + one real NumBAT solve
RUN cd backend && python -m pytest -q -p no:cacheprovider
ENTRYPOINT ["python", "dataset/runner.py"]
