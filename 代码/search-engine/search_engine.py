import json
import os
import re
from collections import defaultdict
from datetime import datetime

class NankaiSearchEngine:
    def __init__(self, data_file="nankai_jobs_exported.json"):
        # 初始化搜索引擎
        self.data_file = data_file
        self.data = []
        self.inverted_index = {}
        
        self.load_exported_data()
        self.build_index()
        
        print(f"搜索引擎初始化完成，共加载 {len(self.data)} 条数据")
    
    def load_exported_data(self):
        # 加载JSON数据文件
        try:
            if os.path.exists(self.data_file):
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    self.data = json.load(f)
                print(f"成功加载 {len(self.data)} 条记录")
            else:
                print(f"数据文件不存在: {self.data_file}")
                self.data = []
        except Exception as e:
            print(f"加载数据错误: {e}")
            self.data = []
    
    def build_index(self):
        # 建立倒排索引
        if not self.data:
            return
            
        print("正在建立搜索索引...")
        self.inverted_index = defaultdict(set)
        
        for i, doc in enumerate(self.data):
            text_fields = [
                doc.get('title', ''),
                doc.get('description', ''),
                doc.get('location', ''),
                doc.get('category', '')
            ]
            
            for text in text_fields:
                if text:
                    words = self.tokenize(text.lower())
                    for word in words:
                        if len(word) > 1:
                            self.inverted_index[word].add(i)
        
        print(f"索引建立完成，词汇表大小: {len(self.inverted_index)}")
    
    def tokenize(self, text):
        # 简单分词
        return re.findall(r'\w+', text)
    
    def calculate_score(self, doc_index, query_words):
        # 计算文档相关性得分，决定顺序
        doc = self.data[doc_index]
        score = 0
        
        title = doc.get('title', '').lower()
        description = doc.get('description', '').lower()
        location = doc.get('location', '').lower()
        
        for word in query_words:
            if word in title:
                score += 10  # 标题权重最高
            if word in description:
                score += 5   # 描述权重中等
            if word in location:
                score += 3   # 地点权重较低
        return score

    def basic_search(self, query_text, size=50):
        # 基本搜索
        if not self.data or not query_text.strip():
            return []
        
        query_words = self.tokenize(query_text.lower())
        if not query_words:
            return []
        
        # 找到候选文档
        candidate_docs = set()
        for word in query_words:
            if word in self.inverted_index:
                candidate_docs.update(self.inverted_index[word])
        
        # 计算得分并排序
        scored_docs = []
        for doc_index in candidate_docs:
            score = self.calculate_score(doc_index, query_words)
            if score > 0:
                scored_docs.append((doc_index, score))
        
        scored_docs.sort(key=lambda x: x[1], reverse=True)
        
        # 格式化结果
        results = []
        for doc_index, score in scored_docs[:size]:
            doc = self.data[doc_index].copy()
            doc['score'] = score
            doc['id'] = doc.get('_id', doc_index)
            doc['highlight'] = self.add_highlight(doc, query_words)
            results.append(doc)
        
        return results

    def document_search(self, query_text, size=50):
        # 文档搜索
        if not self.data:
            return []
        
        query_words = self.tokenize(query_text.lower()) if query_text.strip() else []
        results = []
        
        # 文档关键词
        doc_keywords = ['pdf', 'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx', 
                       '下载', '附件', '通知', '公告']
        
        for i, doc in enumerate(self.data):
            url = doc.get('url', '').lower()
            title = doc.get('title', '').lower()
            description = doc.get('description', '').lower()
            
            # 检查是否为文档类型
            is_document = any(keyword in url or keyword in title or keyword in description 
                            for keyword in doc_keywords)
            
            if is_document:
                score = self.calculate_score(i, query_words) if query_words else 1
                doc_copy = doc.copy()
                doc_copy['score'] = score
                doc_copy['id'] = doc.get('_id', i)
                doc_copy['highlight'] = self.add_highlight(doc, query_words)
                results.append(doc_copy)
        
        results.sort(key=lambda x: x['score'], reverse=True)
        return results[:size]

    def phrase_search(self, phrase_text, size=50):
        # 短语搜索
        if not self.data or not phrase_text.strip():
            return []
        
        phrase_lower = phrase_text.lower()
        results = []
        
        for i, doc in enumerate(self.data):
            title = doc.get('title', '').lower()
            description = doc.get('description', '').lower()
            
            score = 0
            if phrase_lower in title:
                score += 20
            if phrase_lower in description:
                score += 10
            
            if score > 0:
                doc_copy = doc.copy()
                doc_copy['score'] = score
                doc_copy['id'] = doc.get('_id', i)
                doc_copy['highlight'] = self.add_phrase_highlight(doc, phrase_text)
                results.append(doc_copy)
        
        results.sort(key=lambda x: x['score'], reverse=True)
        return results[:size]

    def wildcard_search(self, wildcard_text, size=50):
        # 通配符搜索
        if not self.data or not wildcard_text.strip():
            return []
        
        # 转换通配符为正则表达式
        pattern = wildcard_text.lower().replace('*', '.*').replace('?', '.')
        pattern = f'.*{pattern}.*'
        
        try:
            regex = re.compile(pattern, re.IGNORECASE)
        except re.error:
            return []
        
        results = []
        for i, doc in enumerate(self.data):
            title = doc.get('title', '')
            description = doc.get('description', '')
            location = doc.get('location', '')
            
            score = 0
            if regex.search(title):
                score += 15
            if regex.search(description):
                score += 8
            if regex.search(location):
                score += 5
            
            if score > 0:
                doc_copy = doc.copy()
                doc_copy['score'] = score
                doc_copy['id'] = doc.get('_id', i)
                doc_copy['highlight'] = self.add_wildcard_highlight(doc, regex)
                results.append(doc_copy)
        
        results.sort(key=lambda x: x['score'], reverse=True)
        return results[:size]

    def add_highlight(self, doc, query_words):
        # 添加搜索高亮
        if not query_words:
            return {}
            
        highlight = {}
        title = doc.get('title', '')
        description = doc.get('description', '')
        
        # 高亮标题
        highlighted_title = title
        for word in query_words:
            pattern = re.compile(re.escape(word), re.IGNORECASE)
            highlighted_title = pattern.sub(f'<mark>{word}</mark>', highlighted_title)
        
        if highlighted_title != title:
            highlight['title'] = [highlighted_title]
        
        # 高亮描述
        for word in query_words:
            if word.lower() in description.lower():
                start = max(0, description.lower().find(word.lower()) - 50)
                end = min(len(description), start + 200)
                snippet = description[start:end]
                
                pattern = re.compile(re.escape(word), re.IGNORECASE)
                highlighted_snippet = pattern.sub(f'<mark>{word}</mark>', snippet)
                highlight['description'] = [f"...{highlighted_snippet}..."]
                break
        
        return highlight

    def add_phrase_highlight(self, doc, phrase):
        # 短语高亮
        highlight = {}
        title = doc.get('title', '')
        description = doc.get('description', '')
        
        pattern = re.compile(re.escape(phrase), re.IGNORECASE)
        
        # 高亮标题
        highlighted_title = pattern.sub(f'<mark>{phrase}</mark>', title)
        if highlighted_title != title:
            highlight['title'] = [highlighted_title]
        
        # 高亮描述
        if phrase.lower() in description.lower():
            start = max(0, description.lower().find(phrase.lower()) - 50)
            end = min(len(description), start + 200)
            snippet = description[start:end]
            highlighted_snippet = pattern.sub(f'<mark>{phrase}</mark>', snippet)
            highlight['description'] = [f"...{highlighted_snippet}..."]
        
        return highlight

    def add_wildcard_highlight(self, doc, regex):
        # 通配符高亮
        highlight = {}
        title = doc.get('title', '')
        description = doc.get('description', '')
        
        # 高亮标题
        if regex.search(title):
            matches = regex.findall(title)
            highlighted_title = title
            for match in set(matches):
                if match:  # 确保匹配不为空
                    highlighted_title = highlighted_title.replace(match, f'<mark>{match}</mark>')
            highlight['title'] = [highlighted_title]
        
        # 高亮描述
        match_obj = regex.search(description)
        if match_obj:
            start = max(0, match_obj.start() - 50)
            end = min(len(description), match_obj.end() + 50)
            snippet = description[start:end]
            
            matches = regex.findall(snippet)
            for match in set(matches):
                if match:  # 确保匹配不为空
                    snippet = snippet.replace(match, f'<mark>{match}</mark>')
            
            highlight['description'] = [f"...{snippet}..."]
        
        return highlight

    def get_statistics(self):
        # 获取统计信息
        if not self.data:
            return {"total_documents": 0, "categories": [], "locations": []}
        
        categories = defaultdict(int)
        locations = defaultdict(int)
        
        for doc in self.data:
            category = doc.get('category', '未分类')
            location = doc.get('location', '未知')
            categories[category] += 1
            locations[location] += 1
        
        return {
            "total_documents": len(self.data),
            "categories": [{"key": k, "doc_count": v} for k, v in 
                          sorted(categories.items(), key=lambda x: x[1], reverse=True)],
            "locations": [{"key": k, "doc_count": v} for k, v in 
                         sorted(locations.items(), key=lambda x: x[1], reverse=True)]
        }