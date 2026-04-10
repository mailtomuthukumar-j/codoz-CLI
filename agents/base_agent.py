"""
Base Agent — Abstract base class for all agents.

All agents inherit from BaseAgent which provides:
- Access to tool registry, memory, event bus
- Retry logic with exponential backoff
- Structured logging with agent context
- Job status tracking
"""

import logging
import time
from abc import ABC, abstractmethod
from typing import Any, Optional, Callable
from pathlib import Path


class AgentLogger(logging.Logger):
    """Custom logger with agent and job_id context."""
    
    def __init__(self, name: str, agent_name: str = "", job_id: str = ""):
        super().__init__(name)
        self.agent_name = agent_name
        self.job_id = job_id


class AgentLogFilter(logging.Filter):
    """Filter that injects agent context into log records."""
    
    def filter(self, record):
        if not hasattr(record, 'agent'):
            record.agent = getattr(record, 'agent_name', 'system')
        if not hasattr(record, 'job_id'):
            record.job_id = getattr(record, 'job_id', '')
        return True


class BaseAgent(ABC):
    """
    Abstract base class for all agents.
    
    Provides common functionality for tool calls, retry logic,
    event emission, and structured logging.
    """
    
    max_retries: int = 3
    retry_delay: float = 2.0

    def __init__(
        self,
        name: str,
        domain: str,
        job_id: str,
        memory: "AgentMemory" = None,
        registry: "ToolRegistry" = None,
        bus: "EventBus" = None,
        logger: logging.Logger = None
    ):
        """
        Initialize the base agent.
        
        Args:
            name: Agent name (e.g., "planner", "scraper")
            domain: Domain being processed
            job_id: Unique job identifier
            memory: AgentMemory instance
            registry: ToolRegistry instance
            bus: EventBus instance
            logger: Optional logger instance
        """
        self.name = name
        self.domain = domain
        self.job_id = job_id
        self.memory = memory
        self.registry = registry
        self.bus = bus
        self._status = "idle"
        self._logger = logger or self._create_logger()

    def _create_logger(self) -> logging.Logger:
        """Create a logger with agent context."""
        logger = logging.getLogger(f"codoz.{self.name}.{self.job_id[:8]}")
        logger.setLevel(logging.INFO)
        
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s | %(levelname)s | [%(agent)s] %(message)s',
                datefmt='%H:%M:%S'
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)
        
        for handler in logger.handlers:
            handler.addFilter(AgentLogFilter())
        
        return logger

    @abstractmethod
    def run(self, **kwargs) -> Any:
        """
        Execute the agent's main task.
        
        Must be implemented by subclasses.
        
        Args:
            **kwargs: Agent-specific arguments
            
        Returns:
            Agent-specific result
        """
        pass

    def use_tool(self, name: str, **kwargs) -> Any:
        """
        Call a tool through the registry with retry logic.
        
        Args:
            name: Tool name to call
            **kwargs: Arguments for the tool
            
        Returns:
            Result from the tool
            
        Raises:
            Exception: After all retries are exhausted
        """
        def _call():
            if self.registry:
                return self.registry.call(name, **kwargs)
            raise RuntimeError("Tool registry not initialized")
        
        return self.retry(_call)

    def emit(self, event_type: str, payload: dict) -> None:
        """
        Emit an event to the event bus.
        
        Args:
            event_type: Type of event
            payload: Event data
        """
        if self.bus:
            enriched_payload = {
                **payload,
                "agent": self.name,
                "domain": self.domain,
                "job_id": self.job_id
            }
            self.bus.emit(event_type, enriched_payload)

    def log_step(self, message: str, level: str = "info") -> None:
        """
        Log a structured message with agent context.
        
        Args:
            message: Log message
            level: Log level (debug, info, warning, error)
        """
        extra = {"agent_name": self.name, "job_id": self.job_id}
        
        log_level = getattr(self._logger, level.lower(), self._logger.info)
        log_level(message, extra=extra)

    def retry(
        self,
        fn: Callable,
        *args,
        max_retries: int = None,
        backoff_factor: float = None,
        **kwargs
    ) -> Any:
        """
        Execute a function with retry logic and exponential backoff.
        
        Args:
            fn: Function to execute
            *args: Positional arguments for fn
            max_retries: Override default max retries
            backoff_factor: Override default backoff factor
            **kwargs: Keyword arguments for fn
            
        Returns:
            Result from fn
            
        Raises:
            Exception: After all retries are exhausted
        """
        retries = max_retries if max_retries is not None else self.max_retries
        delay = backoff_factor if backoff_factor is not None else self.retry_delay
        
        last_exception = None
        
        for attempt in range(retries + 1):
            try:
                return fn(*args, **kwargs)
            except Exception as e:
                last_exception = e
                
                if attempt < retries:
                    wait_time = delay * (2 ** attempt)
                    self.log_step(
                        f"Retry {attempt + 1}/{retries} after {wait_time:.1f}s: {e}",
                        level="warning"
                    )
                    time.sleep(wait_time)
                else:
                    self.log_step(f"Failed after {retries} retries: {e}", level="error")
        
        raise last_exception

    def set_status(self, status: str, job_queue: "JobQueue" = None) -> None:
        """
        Update agent status in job queue.
        
        Args:
            status: New status string
            job_queue: Optional JobQueue instance
        """
        self._status = status
        self.log_step(f"Status: {status}")
        
        if job_queue:
            current_state = job_queue.get_job(self.job_id)
            if current_state:
                agent_states = current_state.get('agent_state', {})
                agent_states[self.name] = status
                job_queue.update_job(self.job_id, agent_state=agent_states)

    def get_status(self) -> str:
        """Get current agent status."""
        return self._status


class AgentConfig:
    """Configuration helper for agent initialization."""
    
    def __init__(
        self,
        name: str,
        domain: str,
        job_id: str,
        memory: "AgentMemory",
        registry: "ToolRegistry",
        bus: "EventBus",
        logger: logging.Logger = None
    ):
        self.name = name
        self.domain = domain
        self.job_id = job_id
        self.memory = memory
        self.registry = registry
        self.bus = bus
        self.logger = logger
