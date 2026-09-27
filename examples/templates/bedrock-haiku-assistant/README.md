# Bedrock Haiku assistant

A one-agent crew: a fast, concise assistant you can ask anything. The
smallest useful crew template — good for confirming a model profile works
before building something bigger.

## What's inside

- One agent (`haiku-assistant`) with a short, direct system prompt.
- One crew flow with the agent as its sole lead node.

## Setup

Installs as a draft with no bindings needed. After cloning, point the
agent at an Amazon Bedrock Claude Haiku model profile (provider `bedrock`,
model `us.anthropic.claude-haiku-4-5-20251001-v1:0`) and publish — or
leave the model unset to use the workspace default.
