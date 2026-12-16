"""Centralized prompt management and formatting utilities."""

import json
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel


@dataclass(frozen=True)
class PromptTemplate:
    """Reusable role-based prompt template."""

    role_name: str
    system_instruction: str
    user_template: str

    def format_messages(
        self,
        variables: dict[str, Any],
        output_schema: type[BaseModel] | None = None,
    ) -> list[dict[str, str]]:
        """Format system and user messages, optionally appending JSON schema instructions."""
        system_content = self.system_instruction.strip()
        if output_schema is not None:
            schema_json = json.dumps(output_schema.model_json_schema(), indent=2)
            system_content = (
                f"{system_content}\n\n"
                "You MUST respond with valid JSON conforming to this schema:\n"
                f"```json\n{schema_json}\n```"
            )

        user_content = self.user_template.format(**variables).strip()
        return [
            {"role": "system", "content": system_content},
            {"role": "user", "content": user_content},
        ]
