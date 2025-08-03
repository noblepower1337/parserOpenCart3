import requests
from bs4 import BeautifulSoup
import json
import time
import random
import csv
import os
from urllib.parse import urljoin, urlparse
import logging
from datetime import datetime
import re

class OpencartParser:
    def __init__(self, base_url, delay_range=(1, 3)):
        self.base_url = base_url.rstrip('/')
        self.session = requests.Session()
        self.delay_range = delay_range
        self.setup_session()
        self.setup_logging()
        
    def setup_session(self):
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        })
    
    def setup_logging(self):
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('opencart_parser.log'),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger(__name__)
    
    def get_categories(self):
        categories = []
        try:
            response = self.session.get(f"{self.base_url}/index.php?route=common/home")
            soup = BeautifulSoup(response.content, 'html.parser')
            
            category_links = soup.find_all('a', href=re.compile(r'route=product/category'))
            for link in category_links:
                category = {
                    'name': link.get_text(strip=True),
                    'url': urljoin(self.base_url, link.get('href')),
                    'id': self.extract_category_id(link.get('href'))
                }
                categories.append(category)
                
        except Exception as e:
            self.logger.error(f"Error getting categories: {e}")
        
        return categories
    
    def extract_category_id(self, url):
        match = re.search(r'path=(\d+)', url)
        return match.group(1) if match else None
    
    def get_products_from_category(self, category_url, max_pages=50):
        products = []
        page = 1
        
        while page <= max_pages:
            try:
                url = f"{category_url}&page={page}"
                self.logger.info(f"Scraping page {page}: {url}")
                
                response = self.session.get(url, timeout=15)
                soup = BeautifulSoup(response.content, 'html.parser')
                
                product_links = self.extract_product_links(soup)
                if not product_links:
                    self.logger.info(f"No more products found on page {page}")
                    break
                
                for link in product_links:
                    product_data = self.parse_product_page(link)
                    if product_data:
                        products.append(product_data)
                        self.logger.info(f"Parsed product: {product_data.get('name', 'Unknown')}")
                    
                    time.sleep(random.uniform(*self.delay_range))
                
                page += 1
                
            except Exception as e:
                self.logger.error(f"Error on page {page}: {e}")
                break
        
        return products
    
    def extract_product_links(self, soup):
        links = []
        selectors = [
            'a.product-thumb',
            'a[href*="route=product/product"]',
            '.product-layout a[href*="product"]',
            '.product-item a[href*="product"]'
        ]
        
        for selector in selectors:
            elements = soup.select(selector)
            for element in elements:
                href = element.get('href')
                if href and 'route=product/product' in href:
                    full_url = urljoin(self.base_url, href)
                    links.append(full_url)
        
        return list(set(links))
    
    def parse_product_page(self, product_url):
        try:
            response = self.session.get(product_url, timeout=15)
            soup = BeautifulSoup(response.content, 'html.parser')
            
            product = {
                'url': product_url,
                'scraped_at': datetime.now().isoformat(),
                'name': self.extract_product_name(soup),
                'price': self.extract_price(soup),
                'original_price': self.extract_original_price(soup),
                'currency': self.extract_currency(soup),
                'sku': self.extract_sku(soup),
                'model': self.extract_model(soup),
                'manufacturer': self.extract_manufacturer(soup),
                'availability': self.extract_availability(soup),
                'rating': self.extract_rating(soup),
                'reviews_count': self.extract_reviews_count(soup),
                'description': self.extract_description(soup),
                'short_description': self.extract_short_description(soup),
                'images': self.extract_images(soup),
                'attributes': self.extract_attributes(soup),
                'options': self.extract_options(soup),
                'related_products': self.extract_related_products(soup),
                'breadcrumbs': self.extract_breadcrumbs(soup),
                'meta_title': self.extract_meta_title(soup),
                'meta_description': self.extract_meta_description(soup),
                'meta_keywords': self.extract_meta_keywords(soup)
            }
            
            return product
            
        except Exception as e:
            self.logger.error(f"Error parsing product {product_url}: {e}")
            return None
    
    def extract_product_name(self, soup):
        selectors = ['h1', '.product-title h1', '.product-name h1', 'h1.product-title']
        for selector in selectors:
            element = soup.select_one(selector)
            if element:
                return element.get_text(strip=True)
        return ''
    
    def extract_price(self, soup):
        selectors = [
            '.price-new',
            '.price',
            '.product-price',
            '.price-current',
            '.special-price'
        ]
        for selector in selectors:
            element = soup.select_one(selector)
            if element:
                price_text = element.get_text(strip=True)
                return self.clean_price(price_text)
        return ''
    
    def extract_original_price(self, soup):
        selectors = ['.price-old', '.original-price', '.price-before']
        for selector in selectors:
            element = soup.select_one(selector)
            if element:
                price_text = element.get_text(strip=True)
                return self.clean_price(price_text)
        return ''
    
    def clean_price(self, price_text):
        if not price_text:
            return ''
        price = re.sub(r'[^\d.,]', '', price_text)
        return price.replace(',', '.')
    
    def extract_currency(self, soup):
        currency_element = soup.find('span', class_='currency')
        if currency_element:
            return currency_element.get_text(strip=True)
        return ''
    
    def extract_sku(self, soup):
        sku_selectors = [
            'span:contains("SKU")',
            'span:contains("Артикул")',
            'span:contains("Код товара")',
            '.sku',
            '.product-sku'
        ]
        for selector in sku_selectors:
            element = soup.select_one(selector)
            if element:
                return element.get_text(strip=True).replace('SKU:', '').replace('Артикул:', '').strip()
        return ''
    
    def extract_model(self, soup):
        model_selectors = [
            'span:contains("Model")',
            'span:contains("Модель")',
            '.model',
            '.product-model'
        ]
        for selector in model_selectors:
            element = soup.select_one(selector)
            if element:
                return element.get_text(strip=True).replace('Model:', '').replace('Модель:', '').strip()
        return ''
    
    def extract_manufacturer(self, soup):
        manufacturer_selectors = [
            'span:contains("Manufacturer")',
            'span:contains("Производитель")',
            '.manufacturer',
            '.brand'
        ]
        for selector in manufacturer_selectors:
            element = soup.select_one(selector)
            if element:
                return element.get_text(strip=True).replace('Manufacturer:', '').replace('Производитель:', '').strip()
        return ''
    
    def extract_availability(self, soup):
        availability_selectors = [
            '.stock',
            '.availability',
            '.product-stock',
            'span:contains("Stock")',
            'span:contains("Наличие")'
        ]
        for selector in availability_selectors:
            element = soup.select_one(selector)
            if element:
                return element.get_text(strip=True)
        return ''
    
    def extract_rating(self, soup):
        rating_element = soup.select_one('.rating .stars')
        if rating_element:
            stars = rating_element.find_all('span', class_='star')
            return len(stars)
        return 0
    
    def extract_reviews_count(self, soup):
        reviews_element = soup.find('a', href=re.compile(r'review'))
        if reviews_element:
            text = reviews_element.get_text(strip=True)
            match = re.search(r'(\d+)', text)
            return int(match.group(1)) if match else 0
        return 0
    
    def extract_description(self, soup):
        description_selectors = [
            '.tab-content',
            '.product-description',
            '.description',
            '#tab-description'
        ]
        for selector in description_selectors:
            element = soup.select_one(selector)
            if element:
                return element.get_text(strip=True)
        return ''
    
    def extract_short_description(self, soup):
        short_desc_selectors = [
            '.product-summary',
            '.short-description',
            '.product-intro'
        ]
        for selector in short_desc_selectors:
            element = soup.select_one(selector)
            if element:
                return element.get_text(strip=True)
        return ''
    
    def extract_images(self, soup):
        images = []
        img_selectors = [
            '.product-image img',
            '.product-thumb img',
            '.gallery img',
            '.product-photos img'
        ]
        
        for selector in img_selectors:
            img_elements = soup.select(selector)
            for img in img_elements:
                src = img.get('src') or img.get('data-src')
                if src:
                    full_url = urljoin(self.base_url, src)
                    images.append({
                        'url': full_url,
                        'alt': img.get('alt', ''),
                        'title': img.get('title', '')
                    })
        
        return images
    
    def extract_attributes(self, soup):
        attributes = {}
        attr_selectors = [
            'table.attribute',
            '.product-attributes table',
            '.specifications table'
        ]
        
        for selector in attr_selectors:
            table = soup.select_one(selector)
            if table:
                rows = table.find_all('tr')
                for row in rows:
                    cols = row.find_all(['td', 'th'])
                    if len(cols) >= 2:
                        key = cols[0].get_text(strip=True)
                        value = cols[1].get_text(strip=True)
                        if key and value:
                            attributes[key] = value
        
        return attributes
    
    def extract_options(self, soup):
        options = []
        option_selectors = [
            '.product-options',
            '.options',
            '.product-variants'
        ]
        
        for selector in option_selectors:
            option_container = soup.select_one(selector)
            if option_container:
                option_groups = option_container.find_all(['div', 'fieldset'], class_=re.compile(r'option|variant'))
                for group in option_groups:
                    option_name = group.find(['label', 'legend'])
                    if option_name:
                        name = option_name.get_text(strip=True)
                        values = []
                        
                        inputs = group.find_all(['input', 'select', 'option'])
                        for input_elem in inputs:
                            if input_elem.name == 'option':
                                value = input_elem.get_text(strip=True)
                            else:
                                value = input_elem.get('value', '')
                            
                            if value:
                                values.append(value)
                        
                        if values:
                            options.append({
                                'name': name,
                                'values': values
                            })
        
        return options
    
    def extract_related_products(self, soup):
        related = []
        related_selectors = [
            '.related-products',
            '.product-related',
            '.recommended-products'
        ]
        
        for selector in related_selectors:
            container = soup.select_one(selector)
            if container:
                product_links = container.find_all('a', href=re.compile(r'product'))
                for link in product_links:
                    related.append({
                        'name': link.get_text(strip=True),
                        'url': urljoin(self.base_url, link.get('href'))
                    })
        
        return related
    
    def extract_breadcrumbs(self, soup):
        breadcrumbs = []
        breadcrumb_selectors = [
            '.breadcrumb',
            '.breadcrumbs',
            '.navigation'
        ]
        
        for selector in breadcrumb_selectors:
            container = soup.select_one(selector)
            if container:
                links = container.find_all('a')
                for link in links:
                    breadcrumbs.append({
                        'name': link.get_text(strip=True),
                        'url': urljoin(self.base_url, link.get('href'))
                    })
        
        return breadcrumbs
    
    def extract_meta_title(self, soup):
        meta = soup.find('meta', property='og:title')
        if meta:
            return meta.get('content', '')
        
        title = soup.find('title')
        return title.get_text(strip=True) if title else ''
    
    def extract_meta_description(self, soup):
        meta = soup.find('meta', name='description')
        return meta.get('content', '') if meta else ''
    
    def extract_meta_keywords(self, soup):
        meta = soup.find('meta', name='keywords')
        return meta.get('content', '') if meta else ''
    
    def save_to_json(self, products, filename='products.json'):
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(products, f, ensure_ascii=False, indent=2)
        self.logger.info(f"Saved {len(products)} products to {filename}")
    
    def save_to_csv(self, products, filename='products.csv'):
        if not products:
            return
        
        fieldnames = products[0].keys()
        with open(filename, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(products)
        self.logger.info(f"Saved {len(products)} products to {filename}")
    
    def scrape_all_categories(self, max_products_per_category=100):
        all_products = []
        categories = self.get_categories()
        
        for category in categories:
            self.logger.info(f"Scraping category: {category['name']}")
            products = self.get_products_from_category(
                category['url'], 
                max_pages=max_products_per_category//20
            )
            
            for product in products:
                product['category'] = category['name']
                product['category_id'] = category['id']
            
            all_products.extend(products)
            self.logger.info(f"Found {len(products)} products in category {category['name']}")
        
        return all_products

parser = OpencartParser('https://example-opencart.com')
all_products = parser.scrape_all_categories(max_products_per_category=50)
parser.save_to_json(all_products, 'opencart_products.json')
parser.save_to_csv(all_products, 'opencart_products.csv')
print(f"Total products scraped: {len(all_products)}")