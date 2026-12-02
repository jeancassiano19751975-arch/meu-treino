# Testes do Meu Treino

Rodam sozinhos no GitHub a cada envio (aba **Actions › Testes**). Se algum falhar, aparece um ❌ no commit e o GitHub manda e-mail.

Pra rodar no computador:

```
pip install pytest pytest-playwright
python -m playwright install chromium
python -m pytest tests -q
```

Os testes abrem uma **cópia** do site com um "gancho" (`window.__t`) pra mexer por dentro. O site de verdade não muda.
