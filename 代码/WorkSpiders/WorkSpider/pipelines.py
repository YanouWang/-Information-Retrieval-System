import json
import os
from datetime import datetime

class JsonWriterPipeline:
    def __init__(self):
        self.items_count = 0
        self.file = None
        self.output_file = 'NankaiWork.json'
    
    def open_spider(self, spider):
        self.file = open(self.output_file, 'w', encoding='utf-8')
        spider.logger.info(f"开始写入文件: {self.output_file}")
    
    def close_spider(self, spider):
        if self.file:
            self.file.close()
        
        # 计算文件大小
        if os.path.exists(self.output_file):
            file_size = os.path.getsize(self.output_file) / (1024 * 1024)  # MB
            spider.logger.info(f"爬取完成!")
            spider.logger.info(f"总计处理item数量: {self.items_count}")
            spider.logger.info(f"输出文件: {self.output_file}")
            spider.logger.info(f"文件大小: {file_size:.2f} MB")
            
            # 计算爬取时间
            if hasattr(spider, 'start_time'):
                elapsed_time = datetime.now() - spider.start_time
                spider.logger.info(f"爬取耗时: {elapsed_time}")
        
    def process_item(self, item, spider):
        try:
            # 转换为字典
            item_dict = dict(item)
            
            # 写入JSON行
            line = json.dumps(item_dict, ensure_ascii=False) + '\n'
            self.file.write(line)
            self.file.flush()  # 立即写入磁盘
            
            self.items_count += 1
            
            # 每1000条记录输出一次进度
            if self.items_count % 1000 == 0:
                spider.logger.info(f"已处理 {self.items_count} 条数据")
            
            return item
            
        except Exception as e:
            spider.logger.error(f"处理item时出错: {e}")
            return item

class PageCountPipeline:
    def __init__(self):
        self.page_count = 0
    
    def process_item(self, item, spider):
        if hasattr(spider, 'page_count'):
            self.page_count = spider.page_count
            
            # 每5000页输出一次进度
            if self.page_count % 5000 == 0:
                spider.logger.info(f"已访问 {self.page_count} 个页面")
        
        return item

class DataCleanPipeline:
    def process_item(self, item, spider):
        # 清洗RecruitPostName
        if item.get('RecruitPostName'):
            if isinstance(item['RecruitPostName'], list):
                item['RecruitPostName'] = [self.clean_text(text) for text in item['RecruitPostName'] if text]
            else:
                item['RecruitPostName'] = [self.clean_text(item['RecruitPostName'])]
        
        # 清洗其他字段
        for field in ['LocationName', 'Responsibility', 'CategoryName']:
            if item.get(field):
                item[field] = self.clean_text(item[field])
        
        # 验证必要字段
        if not item.get('RecruitPostName') or not item['RecruitPostName'][0]:
            spider.logger.debug("跳过空标题的item")
            raise DropItem("Empty title")
        
        return item
    
    def clean_text(self, text):
        if not text:
            return ''
        
        if isinstance(text, list):
            text = ' '.join(str(t) for t in text if t)
        
        # 移除多余的空白字符
        cleaned = str(text).strip()
        cleaned = ' '.join(cleaned.split())  # 移除多余空格
        
        return cleaned

# 用于处理大量数据的异常类
from scrapy.exceptions import DropItem