"""Response models for LexGPT façade tools."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ToolCallResponse(BaseModel):
    success: bool
    tool: str
    result: Optional[Any] = None
    content: Optional[Any] = None
    is_error: bool = False
    message: Optional[str] = None
    error: Optional[Dict[str, Any]] = None


class ToolListResponse(BaseModel):
    success: bool
    catalog: List[Dict[str, Any]] = Field(default_factory=list)
    live_tools: List[Dict[str, Any]] = Field(default_factory=list)
    error: Optional[Dict[str, Any]] = None
