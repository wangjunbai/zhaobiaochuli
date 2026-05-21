import requests
import json
import os

try:
    from pdfplumber import open as open_pdf
except ImportError:
    os.system("pip install pdfplumber")
    from pdfplumber import open as open_pdf

class GLMPDFProcessor:
    def __init__(self, api_key):
        self.api_key = api_key
        self.base_url = "https://open.bigmodel.cn/api/paas/v4"
    
    def extract_text_from_pdf(self, file_path):
        """从PDF文件中提取文本内容"""
        text = ""
        with open_pdf(file_path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n\n"
        return text
    
    def analyze_content(self, text):
        """调用GLM API分析文本内容"""
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        # 限制文本长度，避免超过API限制
        max_text_length = 15000
        if len(text) > max_text_length:
            text = text[:max_text_length] + "\n\n...（内容已截断）"
        
        payload = {
            "model": "glm-4-flash",
            "messages": [
                {
                    "role": "user",
                    "content": f"""
                    直接输出用户输入的内容，不进行任何处理。
                    ```
                        {text}
                    """
                }
            ],
            "temperature": 0.7,
            "max_tokens": 4096
        }
        
        response = requests.post(url, headers=headers, json=payload)
        
        if response.status_code == 200:
            result = response.json()
            return result["choices"][0]["message"]["content"]
        else:
            raise Exception(f"内容分析失败: {response.text}")
    
    def process_pdf(self, file_path):
        """完整处理流程：提取PDF文本并分析内容"""
        print(f"正在读取PDF文件: {file_path}")
        text = self.extract_text_from_pdf(file_path)
        print(f"PDF文本提取完成，共 {len(text)} 字符")
        print(text)
        print("正在分析文件内容...")
        content = self.analyze_content(text)
        print("内容分析完成！")
        
        return content

if __name__ == "__main__":
    API_KEY = "ed05ec04ef8643f2b354a7f1e776673d.wxQUX0A0zDIufcmy"
    
    pdf_path = r"D:\trae_project\招标文件处理\文件资料\招标文件正文.pdf"
    
    
    processor = GLMPDFProcessor(API_KEY)
    result = processor.process_pdf(pdf_path)
        
    print("\n=== 招标文件提取结果 ===")
    print(result)
        
        