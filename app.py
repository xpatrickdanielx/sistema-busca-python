# ============================================================
# app.py - Servidor Python com Flask (APENAS APIs PARA CNPJ)
# ============================================================

from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
import sqlite3
import requests
import os
import re
from email_config import enviar_email, formatar_resultados

app = Flask(__name__)
CORS(app)

# ============================================================
# BLOCO 1: CONEXÃO COM O BANCO DE DADOS
# ============================================================

def get_db_connection():
    conn = sqlite3.connect('banco.db')
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    conn.execute('''
        CREATE TABLE IF NOT EXISTS registros (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome VARCHAR(200) NOT NULL,
            descricao TEXT,
            categoria VARCHAR(100),
            data_criacao TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

init_db()

# ============================================================
# BLOCO 2: FUNÇÃO PARA CONSULTAR CNPJ NAS APIs
# ============================================================

def consultar_cnpj_api(cnpj_limpo):
    """
    Consulta o CNPJ em várias APIs até encontrar.
    Retorna um dicionário com os dados ou None se não encontrar.
    """
    print(f'🔍 Consultando CNPJ {cnpj_limpo} nas APIs...')
    
    # Lista de APIs para tentar (ordem de preferência)
    apis = [
        {
            'nome': 'BrasilAPI',
            'url': f'https://brasilapi.com.br/api/cnpj/v1/{cnpj_limpo}',
            'transformar': lambda d: {
                'nome': d.get('nome_fantasia') or d.get('razao_social') or 'Empresa não informada',
                'cnpj': d.get('cnpj', cnpj_limpo),
                'razao_social': d.get('razao_social', 'Não informado'),
                'nome_fantasia': d.get('nome_fantasia', 'Não informado'),
                'situacao': d.get('situacao', 'Não informado'),
                'data_abertura': d.get('data_abertura', 'Não informado'),
                'municipio': d.get('municipio', 'Não informado'),
                'uf': d.get('uf', ''),
                'cnae': d.get('cnae_fiscal_descricao', 'Não informado')
            }
        },
        {
            'nome': 'MinhaReceita',
            'url': f'https://minhareceita.org/api/cnpj/{cnpj_limpo}',
            'transformar': lambda d: {
                'nome': d.get('nome_fantasia') or d.get('razao_social') or 'Empresa não informada',
                'cnpj': d.get('cnpj', cnpj_limpo),
                'razao_social': d.get('razao_social', 'Não informado'),
                'nome_fantasia': d.get('nome_fantasia', 'Não informado'),
                'situacao': d.get('situacao_cadastral') or d.get('situacao', 'Não informado'),
                'data_abertura': d.get('data_abertura', 'Não informado'),
                'municipio': d.get('municipio', 'Não informado'),
                'uf': d.get('uf', ''),
                'cnae': d.get('cnae_fiscal_descricao', 'Não informado')
            }
        },
        {
            'nome': 'ReceitaWS',
            'url': f'https://receitaws.com.br/v1/cnpj/{cnpj_limpo}',
            'transformar': lambda d: {
                'nome': d.get('fantasia') or d.get('nome') or 'Empresa não informada',
                'cnpj': d.get('cnpj', cnpj_limpo),
                'razao_social': d.get('nome', 'Não informado'),
                'nome_fantasia': d.get('fantasia', 'Não informado'),
                'situacao': d.get('situacao', 'Não informado'),
                'data_abertura': d.get('abertura', 'Não informado'),
                'municipio': d.get('municipio', 'Não informado'),
                'uf': d.get('uf', ''),
                'cnae': d.get('atividade_principal', [{}])[0].get('text', 'Não informado')
            }
        }
    ]
    
    for api in apis:
        try:
            print(f'🔄 Tentando {api["nome"]}...')
            response = requests.get(api['url'], timeout=15)
            
            print(f'📡 Status: {response.status_code}')
            
            if response.status_code == 200:
                dados = response.json()
                
                # Verifica se tem dados válidos
                if dados and (dados.get('cnpj') or dados.get('nome') or dados.get('razao_social')):
                    print(f'✅ {api["nome"]} funcionou!')
                    return api['transformar'](dados)
                else:
                    print(f'⚠️ {api["nome"]} retornou dados vazios')
            else:
                print(f'⚠️ {api["nome"]} retornou status {response.status_code}')
                
        except Exception as erro:
            print(f'❌ {api["nome"]} falhou: {erro}')
    
    print(f'❌ Nenhuma API encontrou o CNPJ {cnpj_limpo}')
    return None

# ============================================================
# BLOCO 3: ENDPOINT DE BUSCA (COM ENVIO POR EMAIL)
# ============================================================

@app.route('/buscar', methods=['GET'])
def buscar():
    termo = request.args.get('q', '')
    email = request.args.get('email', '')
    
    print(f'\n{"="*60}')
    print(f'🔍 RECEBIDA BUSCA: "{termo}"')
    print(f'📧 Email: {email}')
    print(f'{"="*60}')
    
    if not termo.strip():
        return jsonify([])
    
    resultados = []
    
    # ============================================================
    # VERIFICA SE É UM CNPJ (14 dígitos)
    # ============================================================
    cnpj_limpo = re.sub(r'\D', '', termo)
    print(f'🔢 Números extraídos: "{cnpj_limpo}" (tamanho: {len(cnpj_limpo)})')
    
    if len(cnpj_limpo) == 14:
        # 🔥 É CNPJ, consulta DIRETO nas APIs (SEM BANCO)
        print(f'✅ É UM CNPJ! Consultando APIs...')
        
        dados_cnpj = consultar_cnpj_api(cnpj_limpo)
        
        if dados_cnpj:
            # Formata o resultado
            descricao = f"CNPJ: {dados_cnpj.get('cnpj', cnpj_limpo)}"
            descricao += f"\nRazão Social: {dados_cnpj.get('razao_social', 'Não informado')}"
            descricao += f"\nNome Fantasia: {dados_cnpj.get('nome_fantasia', 'Não informado')}"
            descricao += f"\nSituação: {dados_cnpj.get('situacao', 'Não informado')}"
            descricao += f"\nData Abertura: {dados_cnpj.get('data_abertura', 'Não informado')}"
            descricao += f"\nCidade: {dados_cnpj.get('municipio', 'Não informado')} - {dados_cnpj.get('uf', '')}"
            descricao += f"\nAtividade: {dados_cnpj.get('cnae', 'Não informado')}"
            
            resultados.append({
                'nome': dados_cnpj.get('nome', 'Empresa não informada'),
                'descricao': descricao,
                'categoria': 'CNPJ - Consulta Online'
            })
            
            print(f'✅ CNPJ encontrado: {dados_cnpj.get("nome")}')
        else:
            print(f'⚠️ Nenhuma API encontrou o CNPJ')
    
    else:
        # ============================================================
        # NÃO É CNPJ, BUSCA NO BANCO DE DADOS
        # ============================================================
        print(f'📚 Não é CNPJ, buscando no banco de dados...')
        
        conn = get_db_connection()
        cursor = conn.execute('''
            SELECT * FROM registros 
            WHERE nome LIKE ? 
               OR descricao LIKE ? 
               OR categoria LIKE ?
            ORDER BY nome
            LIMIT 50
        ''', (f'%{termo}%', f'%{termo}%', f'%{termo}%'))
        
        rows = cursor.fetchall()
        conn.close()
        
        resultados = [dict(row) for row in rows]
        print(f'📊 Encontrados no banco: {len(resultados)}')
    
    print(f'\n📤 TOTAL DE RESULTADOS: {len(resultados)}')
    print(f'{"="*60}\n')
    
    # ============================================================
    # ENVIA POR EMAIL (SE TIVER EMAIL)
    # ============================================================
    if email and email.strip():
        corpo = formatar_resultados(resultados, termo)
        assunto = f"🔍 Resultados da consulta: {termo}"
        
        enviado = enviar_email(email, assunto, corpo)
        
        if enviado:
            return jsonify({
                'mensagem': 'Os dados da busca serão enviados ao e-mail cadastrado',
                'email': email,
                'total': len(resultados)
            })
        else:
            return jsonify({
                'erro': 'Não foi possível enviar o email. Tente novamente.'
            }), 500
    
    return jsonify(resultados)

# ============================================================
# BLOCO 4: CONSULTA CNPJ (FUNÇÃO AUXILIAR)
# ============================================================

def consultar_cnpj(numero):
    cnpj_limpo = ''.join(filter(str.isdigit, numero))
    
    if len(cnpj_limpo) != 14:
        raise ValueError('CNPJ deve ter 14 dígitos')
    
    dados = consultar_cnpj_api(cnpj_limpo)
    
    if dados:
        return dados
    else:
        return {
            'cnpj': cnpj_limpo,
            'razao_social': f'CNPJ {cnpj_limpo} - Não encontrado',
            'nome_fantasia': f'CNPJ {cnpj_limpo}',
            'situacao': 'Não informado',
            'data_abertura': 'Não informado',
            'municipio': 'Não informado',
            'uf': 'Não informado',
            'cnae': 'Não informado'
        }

# ============================================================
# BLOCO 5: ENDPOINT PARA CONSULTAR CNPJ
# ============================================================

@app.route('/cnpj/<cnpj>', methods=['GET'])
def consultar_cnpj_endpoint(cnpj):
    try:
        dados = consultar_cnpj(cnpj)
        
        resultado = {
            'empresa': {
                'cnpj': dados.get('cnpj'),
                'razao_social': dados.get('razao_social'),
                'nome_fantasia': dados.get('nome_fantasia'),
                'situacao': dados.get('situacao'),
                'data_abertura': dados.get('data_abertura')
            },
            'localizacao': {
                'cidade': dados.get('municipio'),
                'uf': dados.get('uf')
            },
            'atividade': {
                'principal': dados.get('cnae')
            }
        }
        
        return jsonify(resultado)
    except ValueError as erro:
        return jsonify({'erro': str(erro)}), 400
    except Exception as erro:
        return jsonify({'erro': 'Não foi possível consultar o CNPJ'}), 500

# ============================================================
# BLOCO 6: ENDPOINT PARA CONSULTAR E SALVAR CNPJ
# ============================================================

@app.route('/cnpj-salvar/<cnpj>', methods=['GET'])
def consultar_e_salvar_cnpj(cnpj):
    try:
        dados = consultar_cnpj(cnpj)
        
        nome_fantasia = dados.get('nome_fantasia') or dados.get('razao_social') or 'Nome não encontrado'
        
        descricao = f"""
            📌 CNPJ: {dados['cnpj']}
            🏢 Razão Social: {dados['razao_social']}
            🏷️ Nome Fantasia: {dados['nome_fantasia']}
            📊 Situação: {dados['situacao']}
            📍 Cidade: {dados['municipio']} - {dados['uf']}
            🔍 Atividade Principal: {dados['cnae']}
        """.strip()
        
        conn = get_db_connection()
        conn.execute(
            'INSERT INTO registros (nome, descricao, categoria) VALUES (?, ?, ?)',
            (nome_fantasia, descricao, 'CNPJ - Receita Federal')
        )
        conn.commit()
        conn.close()
        
        return jsonify({
            'mensagem': f'✅ Empresa "{nome_fantasia}" salva com sucesso!',
            'dados': dados
        })
        
    except ValueError as erro:
        return jsonify({'erro': str(erro)}), 400
    except Exception as erro:
        return jsonify({'erro': 'Não foi possível salvar o CNPJ'}), 500

# ============================================================
# BLOCO 7: ROTA PRINCIPAL (FRONT-END)
# ============================================================

@app.route('/')
def index():
    return render_template('index.html')

# ============================================================
# BLOCO 8: ENDPOINT DE TESTE
# ============================================================

@app.route('/teste', methods=['GET'])
def teste():
    return jsonify({'mensagem': '🚀 Servidor Python + Flask funcionando!'})

# ============================================================
# BLOCO 9: INICIANDO O SERVIDOR
# ============================================================

if __name__ == '__main__':
    print('=' * 50)
    print('✅ Servidor rodando em http://localhost:5000')
    print('📝 Teste: http://localhost:5000/teste')
    print('🔍 Busca: http://localhost:5000/buscar?q=ana')
    print('🏢 CNPJ: http://localhost:5000/cnpj/18236120000158')
    print('📧 Email: Os resultados serão enviados por email')
    print('=' * 50)
    print('🟢 Servidor pronto para receber requisições!')
    app.run(debug=True, port=5000)