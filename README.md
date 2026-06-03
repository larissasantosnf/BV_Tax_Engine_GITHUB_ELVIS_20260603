# BV Tax Engine

Copia preparada para desenvolvimento e testes reais do motor de apuracao fiscal BV.

## Estrutura

- `backend/`: API Flask, motores Python e persistencia local de sessoes.
- `frontend/`: interface React/TanStack que consome o backend Flask.

## Como rodar localmente

1. Instale as dependencias Python:

```powershell
py -m pip install -r requirements.txt
```

2. Instale as dependencias do frontend:

```powershell
cd frontend
npm install
```

3. Volte para a raiz e execute:

```powershell
.\INICIAR_BV_TAX_ENGINE.bat
```

4. Acesse:

- Frontend: http://127.0.0.1:3034
- Backend Flask: http://127.0.0.1:5001

## Observacoes

- A tela de dashboard pode usar dados demonstrativos.
- Upload, cruzamento, tratamento, simulacao e sheets devem usar o backend Flask real.
- `backend/data/` e `backend/logs/` ficam vazios no GitHub; os arquivos reais sao criados localmente durante os testes.
