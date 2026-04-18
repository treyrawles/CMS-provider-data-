.PHONY: help install fetch decompress sample analyze index prototype clean

help:
	@echo "CMS National Provider Directory — analysis workflow"
	@echo ""
	@echo "  make install     install Python deps (fastapi, zstandard, ...)"
	@echo "  make fetch       download the NDJSON.zst bundles from directory.cms.gov"
	@echo "  make decompress  zstd -d every *.zst under data/raw/ -> data/decompressed/"
	@echo "  make sample      write the first N=200 lines of each resource to samples/"
	@echo "  make analyze     schema + stats + quality report -> analysis/output/"
	@echo "  make index       build a sqlite FTS index of practitioners/orgs"
	@echo "  make prototype   run the FastAPI prototype on http://127.0.0.1:8000"
	@echo "  make clean       remove derived artifacts (keeps data/raw/)"

install:
	python3 -m pip install -r requirements.txt

fetch:
	bash scripts/fetch.sh

decompress:
	bash scripts/decompress.sh

sample:
	python3 scripts/sample.py

analyze:
	python3 scripts/analyze.py

index:
	python3 scripts/build_index.py

prototype:
	python3 -m uvicorn prototype.app:app --reload --host 127.0.0.1 --port 8000

clean:
	rm -rf analysis/output/ data/decompressed/ *.sqlite *.db
