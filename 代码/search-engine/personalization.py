import sqlite3
from datetime import datetime
from collections import Counter
from urllib.parse import urlparse


class PersonalizationEngine:
    def __init__(self, db_path='search_logs.db'):
        self.db_path = db_path
    
    def get_user_preferences(self, user_session_id):
        # 获取用户个性化偏好
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # 获取用户搜索历史
            cursor.execute('''
                SELECT query, search_type, results_count 
                FROM search_logs 
                WHERE user_session = ? 
                ORDER BY timestamp DESC 
                LIMIT 50
            ''', (user_session_id,))
            search_history = cursor.fetchall()
            
            # 获取用户点击历史
            cursor.execute('''
                SELECT clicked_url, clicked_title, position, query
                FROM click_logs 
                WHERE user_session = ? 
                ORDER BY timestamp DESC 
                LIMIT 50
            ''', (user_session_id,))
            click_history = cursor.fetchall()
            
            conn.close()
            
            # 分析偏好
            preferences = {
                'preferred_categories': [],
                'preferred_locations': [],
                'preferred_keywords': [],
                'click_position_bias': 0.0,
                'search_type_preference': {},
                'session_id': user_session_id,
                'clicked_content_keywords': []
            }
            
            # 分析搜索关键词偏好
            all_queries = [item[0] for item in search_history]
            keyword_counter = Counter()
            for query in all_queries:
                keywords = query.lower().split()
                keyword_counter.update(keywords)
            
            preferences['preferred_keywords'] = [kw for kw, count in keyword_counter.most_common(10)]
            
            # 分析点击内容的关键词偏好
            clicked_titles = [item[1] for item in click_history if item[1]]
            clicked_keyword_counter = Counter()
            for title in clicked_titles:
                words = title.lower().split()
                for word in words:
                    if len(word) > 2:  # 忽略太短的词
                        clicked_keyword_counter.update([word])
            
            preferences['clicked_content_keywords'] = [kw for kw, count in clicked_keyword_counter.most_common(10)]
            
            # 分析搜索类型偏好
            search_types = [item[1] for item in search_history]
            type_counter = Counter(search_types)
            preferences['search_type_preference'] = dict(type_counter)
            
            # 分析点击位置偏好
            if click_history:
                positions = [item[2] for item in click_history if item[2] is not None]
                if positions:
                    preferences['click_position_bias'] = sum(positions) / len(positions)
            
            # 从点击的标题中提取类别信息
            categories = []
            locations = []
            for title in clicked_titles:
                title_lower = title.lower()
                # 简单的类别检测
                if any(word in title_lower for word in ['教师', '教授', '教学']):
                    categories.append('教育')
                if any(word in title_lower for word in ['管理', '行政']):
                    categories.append('管理')
                if any(word in title_lower for word in ['技术', '工程师', '开发']):
                    categories.append('技术')
                # 地点检测
                if '天津' in title_lower:
                    locations.append('天津')
            
            preferences['preferred_categories'] = list(set(categories))
            preferences['preferred_locations'] = list(set(locations))
            
            return preferences
            
        except Exception as e:
            print(f"获取用户偏好失败: {e}")
            return {
                'preferred_categories': [],
                'preferred_locations': [],
                'preferred_keywords': [],
                'click_position_bias': 0.0,
                'search_type_preference': {},
                'session_id': user_session_id,
                'clicked_content_keywords': []
            }
    
    def get_user_click_patterns(self, user_session_id):
        # 获取用户点击模式分析
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # 获取用户点击的URL、标题和对应的查询
            cursor.execute('''
                SELECT clicked_url, clicked_title, query, position
                FROM click_logs 
                WHERE user_session = ? 
                ORDER BY timestamp DESC 
                LIMIT 100
            ''', (user_session_id,))
            
            click_data = cursor.fetchall()
            conn.close()
            
            patterns = {
                'clicked_domains': {},  # 点击的域名频率
                'clicked_keywords': {},  # 点击内容中的关键词频率
                'query_click_map': {},  # 查询到点击的映射
                'title_keywords': {},  # 点击标题中的关键词
                'avg_click_position': 0.0
            }
            
            if not click_data:
                return patterns
            
            # 分析点击的域名
            for url, title, query, position in click_data:
                if url:
                    # 提取域名
                    try:
                        domain = urlparse(url).netloc
                        patterns['clicked_domains'][domain] = patterns['clicked_domains'].get(domain, 0) + 1
                    except:
                        pass
                    
                    # 分析标题关键词
                    if title:
                        title_words = title.lower().split()
                        for word in title_words:
                            if len(word) > 2:  # 忽略太短的词
                                patterns['title_keywords'][word] = patterns['title_keywords'].get(word, 0) + 1
                    
                    # 查询与点击的关联
                    if query:
                        if query not in patterns['query_click_map']:
                            patterns['query_click_map'][query] = []
                        patterns['query_click_map'][query].append({
                            'url': url,
                            'title': title,
                            'position': position
                        })
            
            # 计算平均点击位置
            positions = [pos for _, _, _, pos in click_data if pos is not None]
            if positions:
                patterns['avg_click_position'] = sum(positions) / len(positions)
            
            return patterns
            
        except Exception as e:
            print(f"获取点击模式失败: {e}")
            return {}
    
    def calculate_click_similarity(self, result, click_patterns):
        # 计算结果与用户点击历史的相似度
        try:
            similarity_score = 0.0
            
            # 域名相似度
            result_url = result.get('url', '')
            if result_url:
                try:
                    result_domain = urlparse(result_url).netloc
                    domain_clicks = click_patterns.get('clicked_domains', {}).get(result_domain, 0)
                    if domain_clicks > 0:
                        similarity_score += min(domain_clicks * 0.1, 0.3)  # 最多加0.3分
                except:
                    pass
            
            # 标题关键词相似度
            result_title = result.get('title', '').lower()
            title_keywords = click_patterns.get('title_keywords', {})
            title_words = result_title.split()
            
            for word in title_words:
                if word in title_keywords and len(word) > 2:
                    word_frequency = title_keywords[word]
                    similarity_score += min(word_frequency * 0.05, 0.2)  # 每个词最多加0.2分
            
            # 类别/内容相似度
            result_category = result.get('category', '').lower()
            result_description = result.get('description', '').lower()
            result_content = f"{result_title} {result_category} {result_description}"
            
            for keyword, frequency in title_keywords.items():
                if keyword in result_content:
                    similarity_score += min(frequency * 0.03, 0.15)
            
            return min(similarity_score, 0.8)  # 总点击加分不超过0.8
            
        except Exception as e:
            print(f"计算点击相似度失败: {e}")
            return 0.0
    
    def personalize_results(self, results, user_session_id, query_text):
        # 根据用户偏好对搜索结果进行个性化排序
        if not results or not user_session_id:
            return results
        
        try:
            # 获取用户偏好和点击模式
            user_preferences = self.get_user_preferences(user_session_id)
            click_patterns = self.get_user_click_patterns(user_session_id)
            
            for result in results:
                # 基础评分（原始搜索引擎评分）
                base_score = result.get('score', 0.0)
                personalization_score = 0.0
                
                # 关键词匹配加分
                title = result.get('title', '').lower()
                description = result.get('description', '').lower()
                url = result.get('url', '').lower()
                content = f"{title} {description} {url}"
                
                for keyword in user_preferences.get('preferred_keywords', []):
                    if keyword in content:
                        personalization_score += 0.1

                # 点击内容关键词匹配加分
                for keyword in user_preferences.get('clicked_content_keywords', []):
                    if keyword in content:
                        personalization_score += 0.15  # 点击过的内容关键词权重更高

                # 基于点击历史的相似度加分
                click_score = self.calculate_click_similarity(result, click_patterns)
                personalization_score += click_score
                
                # 类别偏好加分
                category = result.get('category', '').lower()
                for pref_cat in user_preferences.get('preferred_categories', []):
                    if pref_cat.lower() in category:
                        personalization_score += 0.15
                
                # 地点偏好加分
                location = result.get('location', '').lower()
                for pref_loc in user_preferences.get('preferred_locations', []):
                    if pref_loc.lower() in location:
                        personalization_score += 0.1

                # 查询相关性加分
                query_words = query_text.lower().split()
                for word in query_words:
                    if word in user_preferences.get('preferred_keywords', []):
                        personalization_score += 0.05
                
                # 点击位置偏好调整
                position_bias = user_preferences.get('click_position_bias', 0.0)
                if position_bias > 0:
                    # 如果用户倾向于点击后面的结果，给后面的结果加分
                    result_index = results.index(result) + 1
                    if result_index > 3 and position_bias > 3:
                        personalization_score += 0.05
                
                # 计算最终个性化评分
                result['personalization_score'] = personalization_score
                result['final_score'] = base_score + personalization_score
                result['click_boost'] = click_score  # 记录点击加分
                result['keyword_boost'] = personalization_score - click_score  # 记录关键词加分
            
            # 按个性化评分重新排序
            results.sort(key=lambda x: x.get('final_score', 0.0), reverse=True)
            
            return results
            
        except Exception as e:
            print(f"个性化排序失败: {e}")
            return results
    
    def get_personalized_suggestions(self, user_session_id, input_text, limit=8):
        # 获取个性化搜索建议
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            suggestions = []
            input_lower = input_text.lower().strip()
            
            if len(input_lower) == 0:
                # 如果输入为空，返回最近的搜索记录
                cursor.execute('''
                    SELECT DISTINCT query 
                    FROM search_logs 
                    WHERE user_session = ? 
                    ORDER BY timestamp DESC 
                    LIMIT ?
                ''', (user_session_id, limit))
                recent_searches = cursor.fetchall()
                suggestions.extend([{'text': item[0], 'type': 'recent', 'reason': '最近搜索'} for item in recent_searches])
            else:
                # 从用户历史搜索中找匹配的
                cursor.execute('''
                    SELECT query, COUNT(*) as frequency
                    FROM search_logs 
                    WHERE user_session = ? AND LOWER(query) LIKE ?
                    GROUP BY query
                    ORDER BY frequency DESC, timestamp DESC
                    LIMIT ?
                ''', (user_session_id, f'%{input_lower}%', limit//2))
                
                user_matches = cursor.fetchall()
                for query, freq in user_matches:
                    suggestions.append({
                        'text': query,
                        'type': 'personal',
                        'reason': f'您搜索过 {freq} 次',
                        'frequency': freq
                    })
                
                # 从所有用户的热门搜索中找匹配的
                cursor.execute('''
                    SELECT query, COUNT(*) as frequency
                    FROM search_logs 
                    WHERE LOWER(query) LIKE ? AND query NOT IN (
                        SELECT DISTINCT query FROM search_logs WHERE user_session = ?
                    )
                    GROUP BY query
                    ORDER BY frequency DESC
                    LIMIT ?
                ''', (f'%{input_lower}%', user_session_id, limit//2))
                
                popular_matches = cursor.fetchall()
                for query, freq in popular_matches:
                    suggestions.append({
                        'text': query,
                        'type': 'popular',
                        'reason': f'热门搜索 ({freq} 次)',
                        'frequency': freq
                    })
                
                # 基于输入内容的智能补全
                smart_completions = self.get_smart_completions(input_text, user_session_id)
                suggestions.extend(smart_completions)
            
            # 去重并按优先级排序
            seen = set()
            unique_suggestions = []
            for suggestion in suggestions:
                if suggestion['text'] not in seen and suggestion['text'] != input_text:
                    seen.add(suggestion['text'])
                    unique_suggestions.append(suggestion)
            
            # 按类型和频率排序
            def sort_key(item):
                type_priority = {'personal': 0, 'smart': 1, 'popular': 2, 'recent': 3}
                return (type_priority.get(item['type'], 4), -item.get('frequency', 0))
            
            unique_suggestions.sort(key=sort_key)
            conn.close()
            
            return unique_suggestions[:limit]
            
        except Exception as e:
            print(f"获取搜索建议失败: {e}")
            return []
    
    def get_smart_completions(self, input_text, user_session_id):
        # 基于用户偏好的智能补全
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # 获取用户常用关键词
            cursor.execute('''
                SELECT query 
                FROM search_logs 
                WHERE user_session = ?
                ORDER BY timestamp DESC
                LIMIT 50
            ''', (user_session_id,))
            
            user_queries = [item[0] for item in cursor.fetchall()]
            
            # 分析用户偏好的关键词
            user_keywords = set()
            for query in user_queries:
                user_keywords.update(query.lower().split())
            
            # 预定义的智能补全规则
            smart_rules = {
                '天': ['天津', '天津大学', '天津市'],
                '教': ['教师', '教授', '教学', '教育'],
                '管': ['管理', '管理员', '管理岗位'],
                '技': ['技术', '技术员', '技术支持'],
                '研': ['研究', '研究员', '研发'],
                '计': ['计算机', '计算', '会计'],
                '软': ['软件', '软件工程师', '软件开发'],
                '网': ['网络', '网站', '网络管理'],
                '数': ['数据', '数据库', '数学'],
                '行': ['行政', '银行', '执行'],
                '财': ['财务', '财会', '财政'],
                '人': ['人事', '人力资源', '人员'],
                '市': ['市场', '营销', '城市'],
                '工': ['工程师', '工程', '工作'],
                '学': ['学校', '学生', '学术'],
                '医': ['医院', '医生', '医疗'],
                '法': ['法律', '法务', '司法'],
                '国': ['国际', '国企', '外国'],
                '金': ['金融', '银行', '投资'],
                '信': ['信息', '信贷', '通信']
            }
            
            completions = []
            input_lower = input_text.lower()
            
            # 基于规则的补全
            for key, suggestions in smart_rules.items():
                if key in input_lower:
                    for suggestion in suggestions:
                        if suggestion not in input_text:
                            # 如果用户历史中有相关关键词，提高优先级
                            frequency = 1
                            for keyword in user_keywords:
                                if keyword in suggestion.lower():
                                    frequency += 2
                            
                            completions.append({
                                'text': suggestion,
                                'type': 'smart',
                                'reason': '智能推荐',
                                'frequency': frequency
                            })
            
            # 基于用户历史的相关补全
            for keyword in user_keywords:
                if input_lower in keyword and keyword != input_lower:
                    completions.append({
                        'text': keyword,
                        'type': 'smart',
                        'reason': '基于您的偏好',
                        'frequency': 3
                    })
            
            conn.close()
            return completions[:5]  # 返回前5个智能建议
            
        except Exception as e:
            print(f"智能补全失败: {e}")
            return []
    
    def clear_user_preferences(self, user_session_id):
        # 清除用户偏好数据
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # 清除搜索历史
            cursor.execute('DELETE FROM search_logs WHERE user_session = ?', (user_session_id,))
            cursor.execute('DELETE FROM click_logs WHERE user_session = ?', (user_session_id,))
            cursor.execute('DELETE FROM user_preferences WHERE user_session = ?', (user_session_id,))
            
            conn.commit()
            conn.close()
            
            return True
        except Exception as e:
            print(f"清除用户偏好失败: {e}")
            return False