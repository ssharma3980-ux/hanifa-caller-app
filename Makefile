totals.so: totals.cpp
	g++ -O2 -std=c++17 -shared -fPIC $< -o $@
run: totals.so
	python -m uvicorn server:app --host 127.0.0.1 --port 8000
test: totals.so
	python -m unittest -v
