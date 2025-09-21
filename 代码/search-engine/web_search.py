from flask import Flask, render_template, request, jsonify, session
from search_engine import NankaiSearchEngine
from personalization import PersonalizationEngine
import html
from datetime import datetime
import sqlite3
from collections import defaultdict, Counter

app = Flask(__name__)
app.secret_key = 'nankai-search-engine-secret-key'

# 初始化搜索引擎和个性化引擎
try:
    search_engine = NankaiSearchEngine("nankai_jobs_exported.json")
    print("搜索引擎初始化成功")
except Exception as e:
    print(f"搜索引擎初始化失败: {e}")
    search_engine = None

# 初始化个性化引擎
personalization_engine = PersonalizationEngine()

def init_log_database():
    conn = sqlite3.connect('search_logs.db')
    cursor = conn.cursor()
    
    # 检查表是否存在，不存在才创建
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS search_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_session TEXT,
            timestamp TEXT,
            query TEXT,
            search_type TEXT,
            results_count INTEGER,
            user_ip TEXT,
            user_agent TEXT,
            response_time REAL
        )
    ''')

    # 点击日志表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS click_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_session TEXT,
            timestamp TEXT,
            query TEXT,
            clicked_url TEXT,
            clicked_title TEXT,
            user_ip TEXT,
            position INTEGER
        )
    ''')
    
    # 用户偏好表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS user_preferences (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_session TEXT UNIQUE,
            preferences TEXT,
            updated_at TEXT
        )
    ''')
    
    conn.commit()
    conn.close()
    print("数据库表结构已创建")

# 简化的日志函数
def log_search(query, search_type, results_count, user_ip, user_agent, response_time, user_session=None):
    # 记录搜索日志
    try:
        conn = sqlite3.connect('search_logs.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO search_logs 
            (user_session, timestamp, query, search_type, results_count, user_ip, user_agent, response_time)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            user_session,
            datetime.now().isoformat(),
            query,
            search_type,
            results_count,
            user_ip,
            user_agent,
            response_time
        ))
        
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"记录搜索日志失败: {e}")
        
def log_click(query, clicked_url, clicked_title, user_ip, position, user_session=None):
    # 记录点击日志
    try:
        conn = sqlite3.connect('search_logs.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO click_logs 
            (user_session, timestamp, query, clicked_url, clicked_title, user_ip, position)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (
            user_session,
            datetime.now().isoformat(),
            query,
            clicked_url,
            clicked_title,
            user_ip,
            position
        ))
        
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"记录点击日志失败: {e}")

def get_search_stats():
    # 获取搜索统计信息
    try:
        conn = sqlite3.connect('search_logs.db')
        cursor = conn.cursor()
        
        # 总搜索次数
        cursor.execute('SELECT COUNT(*) FROM search_logs')
        total_searches = cursor.fetchone()[0]
        
        # 热门搜索词
        cursor.execute('''
            SELECT query, COUNT(*) as count 
            FROM search_logs 
            GROUP BY query 
            ORDER BY count DESC 
            LIMIT 10
        ''')
        popular_queries = cursor.fetchall()
        
        # 搜索类型统计
        cursor.execute('''
            SELECT search_type, COUNT(*) as count 
            FROM search_logs 
            GROUP BY search_type
        ''')
        search_types = cursor.fetchall()
        
        # 最近搜索
        cursor.execute('''
            SELECT timestamp, query, search_type, results_count 
            FROM search_logs 
            ORDER BY timestamp DESC 
            LIMIT 20
        ''')
        recent_searches = cursor.fetchall()
        
        conn.close()
        
        return {
            'total_searches': total_searches,
            'popular_queries': popular_queries,
            'search_types': search_types,
            'recent_searches': recent_searches
        }
    except Exception as e:
        print(f"获取统计信息失败: {e}")
        return {
            'total_searches': 0,
            'popular_queries': [],
            'search_types': [],
            'recent_searches': []
        }

def getSearchTypeName(search_type):
    # 根据搜索类型返回对应的名称
    type_names = {
        'basic': '基本搜索',
        'document': '文档搜索',
        'phrase': '短语搜索',
        'wildcard': '通配符搜索'
    }
    return type_names.get(search_type, search_type)

# 路由定义
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/status')
def status():
    if search_engine and search_engine.data:
        return jsonify({'success': True, 'total': len(search_engine.data)})
    else:
        return jsonify({'success': False, 'error': '搜索引擎未初始化'})

@app.route('/search', methods=['POST'])
def search():
    if not search_engine:
        return jsonify({'success': False, 'error': '搜索引擎未初始化', 'results': []})
    
    start_time = datetime.now()
    
    # 确保用户有session ID
    if 'user_session_id' not in session:
        session['user_session_id'] = f"user_{datetime.now().timestamp()}_{request.remote_addr}".replace('.', '_')
    
    user_session_id = session['user_session_id']
    
    try:
        data = request.json
        query_type = data.get('type', 'basic')
        query_text = data.get('query', '').strip()
        use_personalization = data.get('personalization', True)
        
        if not query_text:
            return jsonify({'success': False, 'error': '请输入搜索关键词', 'results': []})
        
        # 执行搜索
        if query_type == 'basic':
            results = search_engine.basic_search(query_text)
        elif query_type == 'document':
            results = search_engine.document_search(query_text)
        elif query_type == 'phrase':
            results = search_engine.phrase_search(query_text)
        elif query_type == 'wildcard':
            results = search_engine.wildcard_search(query_text)
        else:
            results = []
        
        # 个性化排序
        if use_personalization and results:
            results = personalization_engine.personalize_results(results, user_session_id, query_text)
        
        # 记录搜索日志
        end_time = datetime.now()
        response_time = (end_time - start_time).total_seconds()
        
        log_search(
            query_text,
            query_type,
            len(results),
            request.remote_addr,
            request.user_agent.string,
            response_time,
            user_session_id
        )
        
        return jsonify({
            'success': True, 
            'results': results, 
            'total': len(results),
            'personalized': use_personalization,
            'session_id': user_session_id
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e), 'results': []})

@app.route('/log_click', methods=['POST'])
def log_click_route():
    # 记录用户点击日志
    try:
        data = request.json
        user_session_id = session.get('user_session_id')
        
        log_click(
            data.get('query', ''),
            data.get('url', ''),
            data.get('title', ''),
            request.remote_addr,
            data.get('position', 0),
            user_session_id
        )
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/search_suggestions', methods=['POST'])
def search_suggestions():
    # 获取搜索建议
    try:
        data = request.json
        input_text = data.get('input', '').strip()
        
        # 确保用户有session ID
        if 'user_session_id' not in session:
            session['user_session_id'] = f"user_{datetime.now().timestamp()}_{request.remote_addr}".replace('.', '_')
        
        user_session_id = session['user_session_id']
        
        # 使用个性化引擎获取建议
        suggestions = personalization_engine.get_personalized_suggestions(user_session_id, input_text)
        
        return jsonify({
            'success': True,
            'suggestions': suggestions,
            'session_id': user_session_id
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e), 'suggestions': []})

@app.route('/get_preferences')
def get_preferences():
    # 获取用户偏好
    user_session_id = session.get('user_session_id')
    if not user_session_id:
        return jsonify({'preferences': {}, 'message': '无用户会话'})
    
    # 使用个性化引擎获取偏好
    preferences = personalization_engine.get_user_preferences(user_session_id)
    return jsonify({'preferences': preferences, 'session_id': user_session_id})

@app.route('/clear_preferences', methods=['POST'])
def clear_preferences():
    # 清除用户偏好
    try:
        user_session_id = session.get('user_session_id')
        if user_session_id:
            # 使用个性化引擎清除偏好
            success = personalization_engine.clear_user_preferences(user_session_id)
            
            if success:
                # 重新生成session
                session['user_session_id'] = f"user_{datetime.now().timestamp()}_{request.remote_addr}".replace('.', '_')
                return jsonify({'success': True, 'message': '偏好已清除'})
            else:
                return jsonify({'success': False, 'error': '清除偏好失败'})
        else:
            return jsonify({'success': False, 'error': '无用户会话'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/stats')
def stats():
    # 获取搜索统计信息
    return jsonify(get_search_stats())

@app.route('/cache/<doc_id>')
def view_cache(doc_id):
    # 查看网页快照
    if not search_engine:
        return "搜索引擎未初始化", 404
    
    # 查找对应的文档
    doc = None
    for item in search_engine.data:
        if str(item.get('_id', '')) == str(doc_id) or str(item.get('id', '')) == str(doc_id):
            doc = item
            break
    
    if not doc:
        return "未找到对应的文档", 404
    
    return render_template('cache.html',
        title=html.escape(doc.get('title', '未知标题')),
        url=html.escape(doc.get('url', '')),
        location=html.escape(doc.get('location', '未知')),
        category=html.escape(doc.get('category', '未分类')),
        crawl_time=html.escape(doc.get('crawl_time', '未知时间')),
        description=html.escape(doc.get('description', '暂无描述')),
        snapshot_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    )

if __name__ == '__main__':
    # 初始化日志数据库
    init_log_database()
    
    print("启动南开招聘搜索引擎...")
    if search_engine and search_engine.data:
        print(f"已加载 {len(search_engine.data)} 条数据")
    print("访问地址: http://localhost:5000")
    print("网页快照功能: 基于爬虫数据生成")
    print("查询日志功能: 已启用")
    print("搜索历史功能: 已启用 (本地存储)")
    print("个性化推荐: 已启用 (基于Session)")
    print("日志存储: search_logs.db")
    print("个性化引擎: PersonalizationEngine 已加载")
    app.run(debug=True, host='0.0.0.0', port=5000)