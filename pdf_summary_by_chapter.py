import requests
import json
import os
import sys

try:
    from pdfplumber import open as open_pdf
except ImportError:
    os.system("pip install pdfplumber")
    from pdfplumber import open as open_pdf

class PDFChapterSummarizer:
    def __init__(self, api_key):
        self.api_key = api_key
        self.base_url = "https://open.bigmodel.cn/api/paas/v4"
    
    def extract_text_from_pdf(self, file_path):
        """从PDF文件中提取文本内容"""
        text = ""
        try:
            with open_pdf(file_path) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n\n"
        except Exception as e:
            print(f"读取PDF文件失败: {e}")
            raise
        return text
    
    def call_glm_api(self, prompt, max_tokens=2048):
        """通用GLM API调用函数"""
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": "glm-4-flash",
            "messages": [
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "temperature": 0.3,
            "max_tokens": max_tokens
        }
        
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=60)
            
            if response.status_code == 200:
                result = response.json()
                return result["choices"][0]["message"]["content"]
            else:
                raise Exception(f"API调用失败: {response.text}")
        except requests.exceptions.Timeout:
            raise Exception("API调用超时")
        except Exception as e:
            raise Exception(f"API调用失败: {str(e)}")
    
    def extract_chapters_with_model(self, text):
        """使用GLM模型从文本中提取目录一级标题"""
        content_for_toc = text[:20000] if len(text) > 20000 else text
        
        prompt = f"""
        请从以下招标文件文本中提取完整的目录结构，只输出一级标题。

        分析规则：
        1. 目录可能跨越多页，请仔细查找所有一级标题
        2. 一级标题通常以"第一章"、"第1章"、"第一章 "、"第1章 "、"一、"、"1."、"1 "等格式开头
        3. 标题后通常会跟随页码数字，然后是下一个标题
        4. 如果没有明确的目录，分析文档结构找出主要章节

        输出格式要求：
        - 每行一个一级标题
        - 只输出标题名称，不包含页码或其他内容
        - 标题格式保持原样（如"第一章 投标邀请"、"1 投标人须知"等）
        - 如果没有找到目录，输出"未找到目录"

        文本内容：
        {content_for_toc}
        """
        
        result = self.call_glm_api(prompt, max_tokens=1024)
        
        chapters = []
        lines = result.strip().split('\n')
        for line in lines:
            line = line.strip()
            if not line:
                continue
            if line == "未找到目录":
                return []
            
            is_chapter = False
            if line.startswith('第') and ('章' in line or '节' in line):
                is_chapter = True
            elif line.startswith('一、') or line.startswith('二、') or line.startswith('三、'):
                is_chapter = True
            elif line[0].isdigit() and (line[1] == '.' or line[1] == '、' or line[1] == ' '):
                is_chapter = True
            
            if is_chapter:
                clean_line = line
                if line.startswith('- ') or line.startswith('* '):
                    clean_line = line[2:].strip()
                if clean_line and 2 < len(clean_line) < 80:
                    chapters.append(clean_line)
        
        return chapters
    
    def find_content_start(self, text, chapters):
        """找到正文开始的位置（跳过目录部分）"""
        if not chapters:
            return 0
        
        first_chapter = chapters[0]
        occurrences = []
        
        start = 0
        while True:
            idx = text.find(first_chapter, start)
            if idx == -1:
                break
            occurrences.append(idx)
            start = idx + len(first_chapter)
        
        if len(occurrences) >= 2:
            return occurrences[1]
        elif occurrences:
            idx = occurrences[0]
            prev_text = text[max(0, idx-500):idx]
            digit_count = sum(1 for c in prev_text if c.isdigit())
            if digit_count > len(prev_text) * 0.1:
                if len(occurrences) >= 2:
                    return occurrences[1]
            return idx
        
        return 0
    
    def split_content_by_chapters(self, text, chapters):
        """根据章节标题将内容分割成多个部分（只提取正文）"""
        sections = []
        
        content_start = self.find_content_start(text, chapters)
        content_text = text[content_start:]
        
        print(f"正文开始位置: {content_start}")
        
        for i, chapter in enumerate(chapters):
            start_idx = content_text.find(chapter)
            if start_idx == -1:
                chapter_parts = chapter.split(' ')
                for part in chapter_parts:
                    if len(part) > 3:
                        idx = content_text.find(part)
                        if idx != -1:
                            start_idx = idx
                            break
            
            if start_idx == -1:
                continue
            
            if i < len(chapters) - 1:
                next_chapter = chapters[i + 1]
                end_idx = content_text.find(next_chapter, start_idx + len(chapter))
                if end_idx == -1:
                    next_parts = next_chapter.split(' ')
                    for part in next_parts:
                        if len(part) > 3:
                            idx = content_text.find(part, start_idx + len(chapter))
                            if idx != -1:
                                end_idx = idx
                                break
                    if end_idx == -1:
                        end_idx = len(content_text)
            else:
                end_idx = len(content_text)
            
            content = content_text[start_idx:end_idx].strip()
            if content and len(content) > 50:
                sections.append({
                    "chapter": chapter,
                    "content": content
                })
        
        return sections
    
    def generate_summary(self, chapter, content):
        """调用GLM API为单个章节生成总结"""
        max_text_length = 12000
        if len(content) > max_text_length:
            content = content[:max_text_length] + "\n\n...（内容已截断）"
        
        prompt = f"""
        请对以下招标文件章节内容进行总结，提取核心要点：

        章节标题：{chapter}

        内容：
        {content}

        总结要求：
        1. 概括本章节的主要内容
        2. 提取关键信息（如项目名称、时间、金额、要求等）
        3. 总结核心要点和重点关注事项
        4. 评分标准(如果有)直接引用原文和解释。
        5. 语言简洁明了，条理清晰
        """
        
        return self.call_glm_api(prompt, max_tokens=2048)
    
    def generate_final_summary(self, chapter_summaries):
        """对所有章节总结进行最终汇总总结"""
        # 构建所有章节总结的文本
        summaries_text = ""
        for item in chapter_summaries:
            summaries_text += f"【{item['chapter']}】\n{item['summary']}\n\n"
        
        prompt = f"""
        请对以下招标文件各章节的总结进行汇总，生成一份完整的项目总结报告：

        各章节总结：
        {summaries_text}

        总结要求：
        1. 概括整个招标文件的核心内容
        2. 提炼关键信息（项目名称、时间节点、金额、核心要求、评分标准、投标要求、投标文件要求、投标时间、投标地点等）
        3. 评分标准直接引用原文和解释。
        4. 总结投标人需要重点关注的事项
        5. 输出格式清晰，条理分明
        """
        
        return self.call_glm_api(prompt, max_tokens=4096)
    
    def process_pdf_by_chapters(self, file_path):
        """完整处理流程：按章节提取内容并生成总结"""
        print(f"正在读取PDF文件: {file_path}")
        text = self.extract_text_from_pdf(file_path)
        print(f"PDF文本提取完成，共 {len(text)} 字符")
        
        print("\n正在使用模型分析目录结构...")
        chapters = self.extract_chapters_with_model(text)
        
        if not chapters:
            print("未识别到章节结构，使用全文总结")
            chapters = ["全文内容"]
            sections = [{
                "chapter": "全文内容",
                "content": text[:15000]
            }]
        else:
            print(f"识别到 {len(chapters)} 个一级标题章节：")
            for i, chapter in enumerate(chapters, 1):
                print(f"  {i}. {chapter}")
            
            print("\n正在按章节分割内容（跳过目录部分）...")
            sections = self.split_content_by_chapters(text, chapters)
            
            if not sections:
                print("章节分割失败，使用全文内容进行总结")
                sections = [{
                    "chapter": "全文内容",
                    "content": text[:15000]
                }]
        
        print("\n正在逐章生成总结...")
        chapter_summaries = []
        for i, section in enumerate(sections, 1):
            print(f"\n--- 处理第 {i} 章：{section['chapter']} ---")
            print(f"内容长度：{len(section['content'])} 字符")
            
            try:
                summary = self.generate_summary(section['chapter'], section['content'])
                chapter_summaries.append({
                    "chapter": section['chapter'],
                    "summary": summary
                })
                print("总结生成完成！")
            except Exception as e:
                print(f"生成总结失败: {e}")
                chapter_summaries.append({
                    "chapter": section['chapter'],
                    "summary": f"生成总结失败: {e}"
                })
        
        # 生成最终汇总总结
        print("\n" + "="*60)
        print("正在生成最终汇总总结...")
        print("="*60)
        try:
            final_summary = self.generate_final_summary(chapter_summaries)
            print("最终汇总总结生成完成！")
        except Exception as e:
            print(f"生成最终汇总总结失败: {e}")
            final_summary = f"生成最终汇总总结失败: {e}"
        
        return chapter_summaries, final_summary
    
    def save_summaries(self, chapter_summaries, final_summary, output_file):
        """保存总结结果到文件"""
        with open(output_file, "w", encoding="utf-8") as f:
            # 写入各章节总结
            for i, item in enumerate(chapter_summaries, 1):
                f.write(f"{'='*60}\n")
                f.write(f"第 {i} 章：{item['chapter']}\n")
                f.write(f"{'='*60}\n")
                f.write(f"{item['summary']}\n\n")
            
            # 写入最终汇总总结
            f.write(f"{'='*60}\n")
            f.write("【项目总览总结】\n")
            f.write(f"{'='*60}\n")
            f.write(f"{final_summary}\n")
        
        print(f"\n总结结果已保存到: {output_file}")

if __name__ == "__main__":
    API_KEY = "ed05ec04ef8643f2b354a7f1e776673d.wxQUX0A0zDIufcmy"
    
    pdf_path = r"D:\trae_project\招标文件处理\文件资料\招标文件正文.pdf"
    
    try:
        summarizer = PDFChapterSummarizer(API_KEY)
        chapter_summaries, final_summary = summarizer.process_pdf_by_chapters(pdf_path)
        
        print("\n" + "="*60)
        print("=== 章节总结结果 ===")
        print("="*60)
        
        for i, item in enumerate(chapter_summaries, 1):
            print(f"\n第 {i} 章：{item['chapter']}")
            print("-" * 40)
            try:
                print(item['summary'])
            except UnicodeEncodeError:
                print(item['summary'].encode('utf-8').decode('gbk', errors='replace'))
        
        print("\n" + "="*60)
        print("=== 项目总览总结 ===")
        print("="*60)
        try:
            print(final_summary)
        except UnicodeEncodeError:
            print(final_summary.encode('utf-8').decode('gbk', errors='replace'))
        
        output_file = "章节总结结果.txt"
        summarizer.save_summaries(chapter_summaries, final_summary, output_file)
        
    except Exception as e:
        print(f"处理失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)