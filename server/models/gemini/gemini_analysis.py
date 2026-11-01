"""
Gemini AI Analysis Service
Provides additional image analysis using Google Gemini API
"""

import os
import base64
import json
import logging
from typing import Optional, Dict, Any
import requests
from config import GEMINI_API_KEY, GEMINI_MODEL, GEMINI_TIMEOUT_SECONDS

logger = logging.getLogger(__name__)


class GeminiAnalysis:
    """Service for Gemini AI image analysis using REST API"""

    def __init__(self):
        self.api_key = GEMINI_API_KEY
        self.model = GEMINI_MODEL
        self.timeout = GEMINI_TIMEOUT_SECONDS
        self.available = bool(self.api_key)

        if not self.available:
            logger.warning("Gemini API key not configured. Gemini analysis will be unavailable.")
        else:
            logger.info("Gemini analysis service initialized")

    def analyze_cotton_leaf(
        self,
        image_path: str,
        crop: str = "cotton"
    ) -> Optional[Dict[str, Any]]:
        """
        Analyze a cotton leaf image using Gemini REST API

        Args:
            image_path: Path to the image file
            crop: Crop type (default: cotton)

        Returns:
            Dictionary with analysis results or None if failed
        """
        if not self.available:
            logger.warning("Gemini analysis not available - no API key configured")
            return None

        try:
            # Read and encode image
            with open(image_path, "rb") as f:
                image_data = f.read()
            base64_image = base64.b64encode(image_data).decode('utf-8')

            # Prepare prompt
            prompt = f"""Analyze this {crop} leaf image for disease identification.

Please provide:
1. Disease name (if any disease is detected)
2. Confidence level (high/medium/low)
3. Symptoms observed
4. Recommended precautions/treatment

Be specific about cotton leaf diseases like:
- Alternaria Leaf Spot
- Bacterial Blight
- Fusarium Wilt
- Verticillium Wilt
- Or state if the leaf appears healthy

Respond in this exact JSON format:
{{"disease": "disease name or healthy", "confidence": "high/medium/low", "symptoms": "symptoms", "precautions": "treatment"}}"""

            # Prepare request to Gemini REST API
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.api_key}"

            payload = {
                "contents": [
                    {
                        "parts": [
                            {"text": prompt},
                            {
                                "inline_data": {
                                    "mime_type": "image/jpeg",
                                    "data": base64_image
                                }
                            }
                        ]
                    }
                ],
                "generationConfig": {
                    "temperature": 0.4,
                    "topK": 32,
                    "topP": 0.95,
                    "maxOutputTokens": 1024
                }
            }

            logger.info(f"Sending image to Gemini: {image_path}")
            response = requests.post(url, json=payload, timeout=self.timeout)
            response.raise_for_status()

            # Parse response
            result = response.json()

            if "candidates" in result and len(result["candidates"]) > 0:
                content = result["candidates"][0]["content"]["parts"][0]["text"]

                # Try to extract JSON from response
                try:
                    # Find JSON in the response
                    start_idx = content.find('{')
                    end_idx = content.rfind('}') + 1
                    if start_idx >= 0 and end_idx > start_idx:
                        json_str = content[start_idx:end_idx]
                        analysis = json.loads(json_str)

                        return {
                            "disease": analysis.get("disease", "unknown"),
                            "confidence": analysis.get("confidence", "unknown"),
                            "symptoms": analysis.get("symptoms", ""),
                            "precautions": analysis.get("precautions", ""),
                            "raw_response": content
                        }
                except json.JSONDecodeError as e:
                    logger.warning(f"Failed to parse Gemini JSON response: {e}")
                    # Return raw response if JSON parsing fails
                    return {
                        "disease": "unknown",
                        "confidence": "unknown",
                        "symptoms": "",
                        "precautions": "",
                        "raw_response": content
                    }

            logger.warning("No candidates in Gemini response")
            return None

        except requests.exceptions.Timeout:
            logger.error("Gemini API request timed out")
            return None
        except requests.exceptions.RequestException as e:
            logger.error(f"Gemini API request failed: {e}")
            return None
        except Exception as e:
            logger.error(f"Gemini analysis failed: {e}")
            return None

    def analyze_batch(
        self,
        image_paths: list,
        crop: str = "cotton"
    ) -> list:
        """
        Analyze multiple images using Gemini

        Args:
            image_paths: List of image file paths
            crop: Crop type

        Returns:
            List of analysis results (one per image)
        """
        results = []
        for i, image_path in enumerate(image_paths, 1):
            logger.info(f"Analyzing image {i}/{len(image_paths)} with Gemini")
            result = self.analyze_cotton_leaf(image_path, crop)
            results.append(result)
        return results
