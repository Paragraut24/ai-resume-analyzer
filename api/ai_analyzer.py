# ai_analyzer.py

import os
import json
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

class ResumeAIAnalyzer:
    def __init__(self):
        self.client = OpenAI(api_key=os.getenv('OPENAI_API_KEY'))
        self.model = "gpt-3.5-turbo"  # Use "gpt-4" or "gpt-4o" if your API key allows

    def stream_analysis(self, resume_text, session_id):
        """
        Stream AI analysis results in real-time for a user resume.
        Yields JSON serializable dicts, suitable for SSE/event stream.
        """
        prompt = f"""
You are an elite HR consultant and ATS expert. Analyze this resume with precision and provide comprehensive feedback.

Resume Text:
{resume_text}

Provide analysis in this EXACT JSON format (valid JSON!):
{{
    "overall_score": <integer 0-100>,
    "ats_score": <integer 0-100>,
    "strengths": ["strength 1", "strength 2", "strength 3"],
    "weaknesses": ["weakness 1", "weakness 2", "weakness 3"],
    "missing_sections": ["section 1", "section 2"],
    "keyword_analysis": "Keyword usage assessment and optimization advice",
    "formatting_feedback": "Formatting and structure critique",
    "specific_recommendations": [
        "Recommendation 1",
        "Recommendation 2",
        "Recommendation 3"
    ],
    "industry_alignment": "How well this resume aligns to current tech industry standards",
    "salary_estimate": "Estimated salary band, e.g. '$80,000-$120,000'",
    "interview_readiness": "Assessment of interview readiness",
    "summary": "2-3 sentence overall assessment"
}}

Emphasize ATS compatibility, quantified achievements, formatting, relevant keywords for tech jobs, and specific next steps.
"""
        try:
            # Initial status message (optional for frontend SSE)
            yield {"status": "Contacting OpenAI GPT...", "progress": 10}

            # Make OpenAI streaming request
            stream = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert resume analyst providing only valid JSON responses."
                    },
                    {"role": "user", "content": prompt}
                ],
                max_tokens=1500,
                temperature=0.4,
                stream=True
            )

            full_response = ""
            chunk_count = 0
            for chunk in stream:
                if chunk.choices[0].delta.content:
                    content = chunk.choices[0].delta.content
                    full_response += content
                    chunk_count += 1
                    if chunk_count % 10 == 0:
                        # Periodically yield progress update
                        yield {"status": "AI processing...", "progress": min(30 + chunk_count, 95)}
            
            # Final result: parse JSON from collected content
            try:
                analysis = json.loads(full_response)
                required_fields = [
                    "overall_score", "ats_score", "strengths", "weaknesses", "missing_sections",
                    "keyword_analysis", "formatting_feedback", "specific_recommendations",
                    "industry_alignment", "salary_estimate", "interview_readiness", "summary"
                ]
                for f in required_fields:
                    if f not in analysis:
                        raise KeyError(f"{f} missing")
                yield {
                    "status": "Analysis complete",
                    "progress": 100,
                    "complete": True,
                    "analysis": analysis,
                    "session_id": session_id
                }
            except Exception as e:
                # Fallback in case of parsing error
                yield {
                    "error": f"OpenAI response parse error: {str(e)}",
                    "raw": full_response
                }
        except Exception as e:
            yield {
                "error": f"OpenAI analysis failed: {str(e)}",
                "session_id": session_id
            }
