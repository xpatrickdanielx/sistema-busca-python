# ============================================================
# app.py - Servidor Python com Flask
# ============================================================

from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
import sqlite3
import requests
import os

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
    
    # Dados de exemplo
    cursor = conn.execute('SELECT COUNT(*) as total FROM registros')
    total = cursor.fetchone()['total']
    
    if total == 0:
        dados_exemplo = [
            ('Ana Oliveira', 'Cliente empresarial desde 2020', 'Clientes'),
            ('Carlos Silva', 'Fornecedor de materiais de construção', 'Fornecedores'),
            ('Tech Solutions', 'Empresa de consultoria em TI', 'Empresas'),
            ('Maria Santos', 'Cliente pessoa física', 'Clientes'),
            ('Produto X', 'Novo produto em desenvolvimento', 'Produtos'),
            ('João Pereira', 'Parceiro de negócios', 'Parceiros'),
            ('Inovação Labs', 'Startup de tecnologia', 'Empresas'),
            ('Material Y', 'Matéria-prima para produção', 'Produtos')
        ]
        conn.executemany(
            'INSERT INTO registros (nome, descricao, categoria) VALUES (?, ?, ?)',
            dados_exemplo
        )
        print('✅ Dados de teste inseridos (8 registros)')
    
    conn.commit()
    conn.close()

# Inicializa o banco
init_db()

# ============================================================
# BLOCO 2: ENDPOINT DE BUSCA
# ============================================================

@app.route('/buscar', methods=['GET'])
def buscar():
    termo = request.args.get('q', '')
    
    if not termo.strip():
        return jsonify([])
    
    conn = get_db_connection()
    
    # 🔥 NOVA QUERY: busca exata primeiro, depois LIKE
    cursor = conn.execute('''
        SELECT * FROM registros 
        WHERE nome LIKE ? 
           OR descricao LIKE ? 
           OR categoria LIKE ?
        ORDER BY 
            CASE 
                WHEN nome = ? THEN 1
                WHEN nome LIKE ? THEN 2
                WHEN descricao LIKE ? THEN 3
                ELSE 4
            END,
            nome
        LIMIT 1
    ''', (
        f'%{termo}%',           # LIKE para nome
        f'%{termo}%',           # LIKE para descricao
        f'%{termo}%',           # LIKE para categoria
        termo,                  # EXATO para nome
        f'{termo}%',            # COMEÇA COM termo
        f'%{termo}%'            # CONTÉM termo
    ))
    
    rows = cursor.fetchall()
    conn.close()
    
    resultados = [dict(row) for row in rows]
    return jsonify(resultados)

# ============================================================
# BLOCO 3: CONSULTA CNPJ
# ============================================================

def consultar_cnpj(numero):
    print(f'🔍 Consultando CNPJ: {numero}')
    
    cnpj_limpo = ''.join(filter(str.isdigit, numero))
    
    if len(cnpj_limpo) != 14:
        raise ValueError('CNPJ deve ter 14 dígitos')
    
    print(f'✅ CNPJ validado: {cnpj_limpo}')
    
    # Lista de APIs para tentar
    apis = [
        {
            'nome': 'MinhaReceita',
            'url': f'https://minhareceita.org/api/cnpj/{cnpj_limpo}'
        },
        {
            'nome': 'ReceitaWS',
            'url': f'https://receitaws.com.br/v1/cnpj/{cnpj_limpo}'
        }
    ]
    
    for api in apis:
        try:
            print(f'🔄 Tentando {api["nome"]}...')
            response = requests.get(api['url'], timeout=10)
            
            if response.status_code in (400, 404):
                print(f'⚠️ {api["nome"]} não encontrou o CNPJ ({response.status_code})')
                continue
            
            dados = response.json()
            
            if dados and dados.get('cnpj'):
                print(f'✅ {api["nome"]} funcionou!')
                
                # 🔥 MELHORIA: usa razão social como fallback para nome fantasia
                razao = dados.get('razao_social') or dados.get('nome') or 'Não informado'
                fantasia = dados.get('nome_fantasia') or dados.get('fantasia') or razao
                
                return {
                    'cnpj': dados.get('cnpj'),
                    'razao_social': razao,
                    'nome_fantasia': fantasia,
                    'situacao': dados.get('situacao') or dados.get('situacao_cadastral') or 'Não informado',
                    'data_abertura': dados.get('data_abertura') or dados.get('abertura') or 'Não informado',
                    'municipio': dados.get('municipio') or 'Não informado',
                    'uf': dados.get('uf') or 'Não informado',
                    'cnae_fiscal_descricao': dados.get('cnae_fiscal_descricao') or 'Não informado',
                    'email': dados.get('email') or 'Não informado',
                    'ddd_telefone_1': dados.get('ddd_telefone_1') or 'Não informado'
                }
                
        except requests.exceptions.RequestException as erro:
            print(f'❌ {api["nome"]} falhou: {str(erro)}')
    
    print(f'❌ Não foi possível obter dados para {cnpj_limpo}')
    return {
        'cnpj': cnpj_limpo,
        'razao_social': f'CNPJ {cnpj_limpo} - Não encontrado',
        'nome_fantasia': f'CNPJ {cnpj_limpo}',
        'situacao': 'Não informado',
        'data_abertura': 'Não informado',
        'municipio': 'Não informado',
        'uf': 'Não informado',
        'cnae_fiscal_descricao': 'Não informado',
        'email': 'Não informado',
        'ddd_telefone_1': 'Não informado'
    }

# ============================================================
# BLOCO 4: ENDPOINT PARA CONSULTAR CNPJ
# ============================================================

@app.route('/cnpj/<cnpj>', methods=['GET'])
def consultar_cnpj_endpoint(cnpj):
    try:
        dados = consultar_cnpj(cnpj)
        
        # 🔥 FORMATA OS DADOS DE FORMA MAIS LIMPA E ORGANIZADA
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
                'uf': dados.get('uf'),
                'logradouro': dados.get('logradouro', 'Não informado'),
                'numero': dados.get('numero', 'Não informado'),
                'bairro': dados.get('bairro', 'Não informado'),
                'cep': dados.get('cep', 'Não informado')
            },
            'contato': {
                'telefone': dados.get('ddd_telefone_1'),
                'email': dados.get('email')
            },
            'atividade': {
                'principal': dados.get('cnae_fiscal_descricao'),
                'capital_social': dados.get('capital_social', 0)
            }
        }
        
        return jsonify(resultado)
    except ValueError as erro:
        return jsonify({'erro': str(erro)}), 400
    except Exception as erro:
        return jsonify({'erro': 'Não foi possível consultar o CNPJ'}), 500

# ============================================================
# BLOCO 5: ENDPOINT PARA CONSULTAR E SALVAR CNPJ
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
            🔍 Atividade Principal: {dados['cnae_fiscal_descricao']}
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
# BLOCO 6: ROTA PRINCIPAL (FRONT-END)
# ============================================================

@app.route('/')
def index():
    return render_template('index.html')

# ============================================================
# BLOCO 7: TESTE
# ============================================================

@app.route('/teste', methods=['GET'])
def teste():
    return jsonify({'mensagem': '🚀 Servidor Python + Flask funcionando!'})

# ============================================================
# BLOCO 8: INICIANDO O SERVIDOR
# ============================================================

if __name__ == '__main__':
    print('=' * 50)
    print('✅ Servidor rodando em http://localhost:5000')
    print('📝 Teste: http://localhost:5000/teste')
    print('🔍 Busca: http://localhost:5000/buscar?q=ana')
    print('🏢 CNPJ: http://localhost:5000/cnpj/18236120000158')
    print('=' * 50)
    print('🟢 Servidor pronto para receber requisições!')
    app.run(debug=True, port=5000)