"""HyDRA-style capability-requirement router: label collection, training and shortfall routing.

Method follows Garg et al., "HyDRA: Hybrid Dynamic Routing Architecture for Heterogeneous LLM
Pools" (arXiv:2605.17106): a ModernBERT encoder with four sigmoid heads predicts how much a query
needs reasoning, code generation, debugging and tool use; a config-driven shortfall match then
picks the cheapest model whose capability profile covers those requirements.
"""

DIMS = ("reasoning", "code_gen", "debugging", "tool_use")
