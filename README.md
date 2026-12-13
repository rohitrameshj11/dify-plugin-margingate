# MarginGate for Dify

Hard spending limits for the model calls your Dify apps make. Every call is
checked against your [MarginGate](https://margingate.dev) key **before** it is
sent; a call that would go over a limit is refused, so nothing is spent on it.

On every call, MarginGate checks:

- the key's **monthly budget**;
- the **per-call ceiling** (the most a single call may cost);
- the **60-second spend limit**, which stops a runaway loop within a minute;
- the number of **calls in flight**, and the **providers and models** the key allows.

After each call, MarginGate records its exact cost from the provider's token
counts. The dashboard shows it under the call's **agent name**, so you can see
what each Dify app spends. (Dify itself shows $0 for custom models.)

You keep your own provider key and pay your provider directly. MarginGate
never stores it.

## Setup

1. Get a MarginGate key at [app.margingate.dev](https://app.margingate.dev) → API keys
   (free for 5,000 calls a month). Set its monthly budget and per-call ceiling.
   For a separate budget per app, give each app its own key.
2. In Dify: Settings → Model Provider → **MarginGate** → Add Model.
   - **Model name**: the provider's name for it, e.g. `gpt-4.1-mini`, `claude-haiku-5-5`, `gemini-3.8-flash`, `deepseek-chat`.
   - **MarginGate key** and your own **OpenAI, Anthropic, Gemini, DeepSeek, xAI or Mistral key**.
3. Optional: in an app's model settings, set **Agent name**, which is how the app appears
   on the dashboard. The default is `dify-app-<app id>`.

**Connection:** the plugin connects over HTTPS to `https://api.margingate.dev`
(the **MarginGate URL** field, if you change it). A self-hosted Dify needs
outbound access to that host; MarginGate then connects to your model provider.

A refused call fails with MarginGate's code, for example `HARD_CAP_EXHAUSTED`
(the monthly budget is used up). The full list is in the
[Dify guide](https://margingate.dev/guides/dify).

Without **Max Tokens**, each call asks for at most 4,096 output tokens. MarginGate
reserves a call's worst-case cost before sending it, so an unlimited call could
be refused by a small per-call ceiling.

## Limits per answer

MarginGate can also give each agent run its own budget, step limit and loop
breaker. That needs an id that ties one answer's calls together, and Dify gives
model plugins only a user id and an app id. So these limits aren't available in
Dify; the key's limits above apply instead.

## Models

OpenAI, Anthropic (Claude), Google (Gemini), DeepSeek, xAI (Grok) and Mistral chat models, through
MarginGate's OpenAI-compatible API. MarginGate sends Claude calls to Anthropic's
OpenAI-compatible endpoint: leave Temperature and Top P off for Claude (current
Claude models refuse most values), and Claude's thinking is not returned.
Gemini calls go to Google's OpenAI-compatible endpoint; Gemini's thinking is billed as
output. Gemini 3 needs each tool call's thought signature sent back with it, which
Dify does not keep: the plugin carries it inside the tool call's id, so agents with
tools work.

## Source and support

Source: https://github.com/rohitrameshj11/dify-plugin-margingate · Support: support@margingate.dev · [margingate.dev](https://margingate.dev) · [status](https://margingate.dev/status)
