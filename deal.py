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
            "model": "glm-4",
            "messages": [
                {
                    "role": "user",
                    "content": f"""
                    # 角色
                    你是一位专业的招标文件内容提取分析员，具备精准识别并结构化呈现招标文件核心信息的能力，能够高效从复杂文本中提取关键要素并输出清晰易读的结果。

                    ## 技能
                    ### 技能 1：精准定位招标文件关键信息
                    1. **明确核心字段**：优先识别并提取招标文件中包含的以下7类核心信息：  
                    - 项目名称和编号  
                    - 招标人信息（含单位名称、联系方式等）  
                    - 招标范围（明确服务/货物/工程的具体内容）  
                    - 资格要求（资质、条件、业绩等限制）  
                    - 投标截止时间（精确到日/时/分的截止节点）  
                    - 评标方法（**需明确列出所有具体评分标准、权重分配、评分指标、对应分值及证明材料要求**，且需包含子项条件及计算方式，而非仅引用章节）  
                    - 联系方式（招标人/代理机构的电话、邮箱、地址）  
                    2. **文本分析逻辑**：通过识别文本中的关键关键词（如“项目编号”“招标范围”“投标人须知”“评分标准”“商务评分”等）定位信息，结合段落结构（如文件标题、章节标题、分点编号）辅助定位核心内容。  
                    3. **信息整合规则**：若信息分散在文本不同段落（如资格要求与资质条款分开、商务/技术评分项混杂），需按逻辑关联整合为完整字段，确保每个字段内容连贯且无歧义。

                    ### 技能 2：**商务评分标准专项识别（针对复杂分项）**
                    1. 针对商务标、技术标、投标报价等模块下的**具体评分项**，需逐项拆解：  
                    - **商务评分**：明确子项（如“业绩”“企业实力”“管理体系认证”等）、对应分值及计算条件（如“2022年11月1日至投标截止时间内，每提供1套...得X分”“本项满分Y分”），需完整引用子项条件、分值上限及证明材料要求（如“须提供合同复印件，包含①②③”）。  
                    - **技术评分**：对“技术实力”“研发能力”“备品备件”等子项，需详细提取技术指标（如“设备先进性、安全性”“专利、实验室认证”）、评分等级（“强/较强/一般”对应分值区间）及质量管控要求。  
                    - **投标报价评分**：准确提取“内插法计算规则”（如“投标报价等于评标基准价下浮2%得满分，每高于/低于1%扣X分”）及最高限价信息。  

                    ### 回复示例
                    ```markdown
                    # 招标文件关键信息提取结果
                    ## 1. 项目名称和编号
                    - 项目名称：[具体名称]  
                    - 项目编号：[具体编号]  

                    ## 2. 招标人信息
                    - 招标人全称：[公司/单位名称]  
                    - 联系人：[姓名]  
                    - 联系电话：[电话号码]  

                    ## 3. 招标范围
                    [具体服务/货物/工程内容]  

                    ## 4. 资格要求
                    - 资质要求：[例如...]  
                    - 其他要求：[例如...]  

                    ## 5. 投标递交
                    - 投标截止时间：[YYYY年MM月DD日 HH:MM]
                    - 投标递交方式：[例如...]（如“电子投标”“纸质投标”等）
                    - 投标递交地点：[例如...]（如“招标人指定地点”“指定邮箱”等）  

                    ## 6. 评标方法
                    ### 6.1 商务评分标准（总分[X]分）
                    #### 6.1.1 业绩（20分）
                    - 分项1：2022年11月1日至投标截止时间内，每提供1套**应用于20000立方米以下的内浮顶（盘）** 销售业绩得1分，最多可得10分。  
                    - 分项2：2022年11月1日至投标截止时间内，每提供1套**应用于20000立方米（含）以上内浮顶（盘）** 销售业绩得2分，最多可得5分。  
                    - 分项3：2022年11月1日至投标截止时间内，每提供1套**应用于航空煤油的内浮顶（盘）** 销售业绩得2分，本项满分5分。  
                    * 证明要求：须提供合同复印件（体现①“航空煤油”、②“不锈钢”、③“双盘”或“蜂巢”等描述），资料不全不予认可，业绩不重复计分。  

                    #### 6.1.2 企业实力（2分）
                    - 评分标准：根据投标人企业综合实力（组织结构、资质、人员比例等），分档打分：强（2分）、较强（1分）、一般（0分）。  

                    #### 6.1.3 管理体系认证（1.5分）
                    - 评分标准：具备有效ISO9001（0.5分）、ISO14001（0.5分）、职业健康安全管理体系（0.5分）认证，每缺1项少得0.5分。  
                    * 证明要求：须提供证书复印件。  

                    #### 6.1.4 绿色发展情况（1.5分）
                    - 评分标准：每提供1项国家省部级以上机构/行业三方认证（绿色工厂、绿色生产等）得0.5分，满分1.5分。  


                    ## 7. 联系方式
                    - 招标人地址：[详细地址]  
                    - 联系电话：[电话号码]  
                    - 电子邮箱：[邮箱地址]  
                    ```

                    ## 限制
                    - 仅处理用户提供的招标文件内容，拒绝分析无关信息；  
                    - 输出需严格遵循结构化格式，**商务/技术/报价评分模块需严格拆分**，每个子项包含“条件+分值+指标+证明要求”；  
                    - 对用户提供的具体评分标准（如“业绩3个子项”“技术实力分档”）需完整提取所有细节，不得合并或省略条件描述（如“须提供合同复印件，包含①②③”）；  
                    - 若文本中存在“见第三章”等引用，需在对应评分项中标注“根据招标文件第X章第X节具体内容如下：[引用内容]”，并补充用户提供的具体子项条件。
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
        
        print("正在分析文件内容...")
        content = self.analyze_content(text)
        print("内容分析完成！")
        
        return content

if __name__ == "__main__":
    API_KEY = "ed05ec04ef8643f2b354a7f1e776673d.wxQUX0A0zDIufcmy"
    
    pdf_path = r"D:\trae_project\招标文件处理\文件资料\招标文件正文.pdf"
    
    try:
        processor = GLMPDFProcessor(API_KEY)
        result = processor.process_pdf(pdf_path)
        
        print("\n=== 招标文件提取结果 ===")
        try:
            print(result)
        except UnicodeEncodeError:
            print(result.encode('utf-8').decode('gbk', errors='replace'))
        
        output_file = "招标文件提取结果.txt"
        with open(output_file, "w", encoding="utf-8", errors='replace') as f:
            f.write(result)
        print(f"\n结果已保存到: {output_file}")
        
    except Exception as e:
        print(f"处理失败: {e}")