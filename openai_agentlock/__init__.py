"""AgentLock authorization middleware for the OpenAI Agents SDK."""

from openai_agentlock.denial import DenialFormatter, default_denial_formatter
from openai_agentlock.identity import Identity, IdentityResolver, default_identity_resolver
from openai_agentlock.registration import lock_agent, lock_tools
from openai_agentlock.wrapper import wrap_function_tool

__all__ = [
    "DenialFormatter",
    "Identity",
    "IdentityResolver",
    "default_denial_formatter",
    "default_identity_resolver",
    "lock_agent",
    "lock_tools",
    "wrap_function_tool",
]

__version__ = "0.1.0"
