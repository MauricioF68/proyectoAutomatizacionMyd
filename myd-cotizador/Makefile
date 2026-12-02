# En Windows sin make: ejecutar los comandos de cada regla directamente.
test:
	python -m pytest -q
evals:
	python evals/run_evals.py --version prueba --base evals/resultados/v2.json
semilla:
	python scripts/sembrar_bd.py
api:
	python scripts/api.py
web:
	cd web && npm install && npm run dev
web-build:
	cd web && npm install && npm run build
escuchar:
	python scripts/escuchar_gmail.py
autorizar:
	python scripts/autorizar_google.py
demo:
	python scripts/demo.py
panel:
	streamlit run app.py
mcp:
	python -m myd.mcp_server
bpmn:
	python bpmn/generar_bpmn.py
lint:
	ruff check src tests evals scripts app.py
.PHONY: test evals semilla api web web-build escuchar autorizar demo panel mcp bpmn lint
