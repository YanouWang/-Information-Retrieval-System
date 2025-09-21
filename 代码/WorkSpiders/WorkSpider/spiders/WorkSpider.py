import json
import scrapy
import re
import datetime
from WorkSpider.items import WorkspiderItem

class NankaiworkspiderSpider(scrapy.Spider):
    name = 'NankaiWorkSpider'
    allowed_domains = ['career.nankai.edu.cn', 'nankai.edu.cn', 'nku.edu.cn']  # 扩展域名
    
    custom_settings = {
        'DOWNLOAD_DELAY': 0.5,  # 减少延迟，加快爬取速度
        'RANDOMIZE_DOWNLOAD_DELAY': 0.2,
        'USER_AGENT': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'COOKIES_ENABLED': True,
        'RETRY_TIMES': 2,
        'CONCURRENT_REQUESTS': 64,  # 大幅增加并发
        'CONCURRENT_REQUESTS_PER_DOMAIN': 16,
        'CLOSESPIDER_PAGECOUNT': 100000,  # 爬取10万个页面后停止
        'DEPTH_LIMIT': 20,  # 增加爬取深度
    }
    
    def __init__(self):
        super().__init__()
        self.page_count = 0
        self.item_count = 0

    def start_requests(self):
        # 大量起始URL，确保能找到足够多的链接
        base_urls = [
            'https://career.nankai.edu.cn/',
            'https://career.nankai.edu.cn/recruitment/',
            'https://career.nankai.edu.cn/correcruit/',
            'https://career.nankai.edu.cn/applyguide/',
        ]
        
        # 添加大量分页URL
        extended_urls = []
        
        # 分页URL模式
        for base_url in base_urls:
            for page in range(1, 501):  # 每个基础URL生成500页
                extended_urls.extend([
                    f"{base_url}?page={page}",
                    f"{base_url}?p={page}",
                    f"{base_url}index_{page}.html",
                    f"{base_url}list_{page}.html",
                    f"{base_url}page_{page}.html",
                    f"{base_url}p{page}.html",
                    f"{base_url}{page}/",
                    f"{base_url}index.php?page={page}",
                    f"{base_url}list.php?page={page}",
                ])
        
        # 日期范围URL（4年 x 12个月 x 31天）
        current_year = datetime.datetime.now().year
        for year in range(current_year - 3, current_year + 1):
            for month in range(1, 13):
                for day in range(1, 32):
                    extended_urls.extend([
                        f"https://career.nankai.edu.cn/{year}/{month:02d}/{day:02d}/",
                        f"https://career.nankai.edu.cn/news/{year}/{month:02d}/{day:02d}/",
                        f"https://career.nankai.edu.cn/info/{year}/{month:02d}/{day:02d}/",
                        f"https://career.nankai.edu.cn/recruitment/{year}/{month:02d}/{day:02d}/",
                        f"https://career.nankai.edu.cn/notice/{year}/{month:02d}/{day:02d}/",
                    ])
        
        # ID范围URL
        for i in range(1, 10001):  # 1万个ID
            extended_urls.extend([
                f"https://career.nankai.edu.cn/detail/{i}/",
                f"https://career.nankai.edu.cn/info/{i}.html",
                f"https://career.nankai.edu.cn/view/{i}/",
                f"https://career.nankai.edu.cn/article/{i}.html",
                f"https://career.nankai.edu.cn/news/{i}/",
                f"https://career.nankai.edu.cn/job/{i}.html",
            ])
        
        # 参数组合URL
        categories = ['news', 'info', 'notice', 'job', 'career', 'recruitment']
        types = ['list', 'detail', 'view', 'show']
        
        for category in categories:
            for type_name in types:
                for i in range(1, 1001):
                    extended_urls.extend([
                        f"https://career.nankai.edu.cn/{category}/{type_name}?id={i}",
                        f"https://career.nankai.edu.cn/{category}/{type_name}/{i}/",
                        f"https://career.nankai.edu.cn/{category}_{type_name}_{i}.html",
                    ])
        
        all_urls = base_urls + extended_urls
        
        self.logger.info(f"生成了 {len(all_urls)} 个起始URL")
        
        for url in all_urls:
            yield scrapy.Request(
                url=url,
                callback=self.parse_any_page,
                dont_filter=False,  # 允许检查所有URL
                errback=self.handle_error
            )

    def parse_any_page(self, response):
        self.page_count += 1
        
        if self.page_count % 1000 == 0:
            self.logger.info(f"已爬取 {self.page_count} 个页面，提取了 {self.item_count} 条数据")
        
        # 尝试提取招聘信息
        job_data = self.try_extract_job_info(response)
        if job_data:
            self.item_count += 1
            yield self.create_work_item(job_data, response.url)
        
        # 发现并访问所有可能的链接
        yield from self.discover_all_links(response)

    def try_extract_job_info(self, response):
        # 获取页面所有文本
        all_text = ' '.join(response.css('::text').getall())
        
        # 检查是否包含招聘关键词
        job_keywords = ['招聘', '职位', '岗位', '人才', '求职', '就业', '工作', '应聘', '面试', '实习']
        has_job_content = any(keyword in all_text for keyword in job_keywords)
        
        if not has_job_content:
            return None
        
        # 尝试提取标题
        title_selectors = [
            'title::text',
            'h1::text', 'h2::text', 'h3::text',
            '.title::text',
            '.page-title::text',
            '.article-title::text',
            '.news-title::text'
        ]
        
        title = ''
        for selector in title_selectors:
            title = response.css(selector).get()
            if title and title.strip():
                title = title.strip()
                break
        
        if not title:
            title = f"页面内容_{self.page_count}"
        
        # 提取主要内容
        content_selectors = [
            '.content',
            '.article-content',
            '.news-content',
            '.main-content',
            'main',
            'article',
            'body'
        ]
        
        content = ''
        for selector in content_selectors:
            content_elements = response.css(selector)
            if content_elements:
                content = ' '.join(content_elements.css('::text').getall())
                break
        
        if not content:
            content = all_text[:500]  # 取前500字符
        
        return {
            'RecruitPostName': title,
            'LocationName': self.extract_location(content),
            'LastUpdateTime': self.extract_date(content),
            'Responsibility': content[:300],
            'CategoryName': self.classify_page_type(response.url)
        }

    def discover_all_links(self, response):
        # 获取所有链接
        all_links = response.css('a::attr(href)').getall()
        
        # 过滤和处理链接
        processed_links = set()
        
        for link in all_links:
            if not link:
                continue
                
            # 跳过特殊链接
            if link.startswith(('javascript:', 'mailto:', 'tel:', '#')):
                continue
            
            # 转换为绝对URL
            absolute_url = response.urljoin(link)
            
            # 检查是否在允许的域名内
            if not any(domain in absolute_url for domain in self.allowed_domains):
                continue
            
            processed_links.add(absolute_url)
        
        # 生成额外的猜测链接
        yield from self.generate_guess_links(response)
        
        # 访问所有发现的链接
        for link in processed_links:
            yield scrapy.Request(
                url=link,
                callback=self.parse_any_page,
                dont_filter=False
            )

    def generate_guess_links(self, response):
        # 生成猜测的URL
        current_url = response.url
        base_url = '/'.join(current_url.split('/')[:3])
        
        # 生成相似URL
        guess_patterns = [
            '/news/', '/info/', '/notice/', '/detail/', '/view/', '/show/',
            '/list/', '/article/', '/job/', '/career/', '/recruitment/',
            '/company/', '/position/', '/apply/', '/guide/'
        ]
        
        for pattern in guess_patterns:
            for i in range(1, 101):  # 每种模式生成100个
                guess_urls = [
                    f"{base_url}{pattern}{i}/",
                    f"{base_url}{pattern}?id={i}",
                    f"{base_url}{pattern}{i}.html",
                    f"{base_url}{pattern}page_{i}.html",
                ]
                
                for guess_url in guess_urls:
                    yield scrapy.Request(
                        url=guess_url,
                        callback=self.parse_any_page,
                        dont_filter=False
                    )

    def classify_page_type(self, url):
        # 根据URL分类页面类型
        if 'recruitment' in url:
            return '招聘会'
        elif 'correcruit' in url:
            return '企业招聘'
        elif 'news' in url:
            return '新闻'
        elif 'notice' in url:
            return '通知'
        elif 'info' in url:
            return '信息'
        elif 'detail' in url:
            return '详情'
        elif 'job' in url:
            return '职位'
        else:
            return '通用页面'

    def create_work_item(self, job_data, url):
        # 将原始数据转换格式
        work_item = WorkspiderItem()
        work_item['RecruitPostName'] = [self.clean_text(job_data.get('RecruitPostName', ''))]
        work_item['LocationName'] = self.clean_text(job_data.get('LocationName', ''))
        work_item['Responsibility'] = self.clean_text(job_data.get('Responsibility', ''))
        work_item['LastUpdateTime'] = self.format_date(job_data.get('LastUpdateTime', ''))
        work_item['CategoryName'] = self.clean_text(job_data.get('CategoryName', ''))
        work_item['PostURL'] = url
        work_item['source'] = 'nankai'
        work_item['crawl_time'] = self.get_current_timestamp()
        return work_item

    def extract_location(self, text):
        # 简单的城市匹配
        cities = ['北京', '上海', '广州', '深圳', '天津', '重庆', '南京', '杭州', '成都', '武汉']
        for city in cities:
            if city in text:
                return city
        return '天津'

    def extract_date(self, text):
        # 使用正则表达式提取日期
        date_patterns = [
            r'\d{4}-\d{1,2}-\d{1,2}',
            r'\d{4}年\d{1,2}月\d{1,2}日',
            r'\d{1,2}/\d{1,2}/\d{4}'
        ]
        
        for pattern in date_patterns:
            match = re.search(pattern, text)
            if match:
                return match.group()
        return ''

    def clean_text(self, text):
        # 清洗文本，去除多余空格和换行符
        if not text:
            return ''
        
        if isinstance(text, (list, tuple)):
            text = ' '.join(str(t) for t in text if t)
        
        return str(text).replace('\t', '').replace('\n', ' ').replace('\r', '').strip()
    
    def format_date(self, date_str):
        # 格式化日期字符串
        if not date_str:
            return ''
        return date_str

    def get_current_timestamp(self):
        # 获取当前时间戳
        return datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    def handle_error(self, failure):
        # 处理请求错误
        pass

    def closed(self, reason):
        self.logger.info(f"爬虫结束！原因: {reason}")
        self.logger.info(f"总共爬取了 {self.page_count} 个页面")
        self.logger.info(f"提取了 {self.item_count} 条有效数据")