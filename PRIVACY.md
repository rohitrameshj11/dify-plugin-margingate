# Privacy

This plugin sends each model call from your Dify app to MarginGate
(api.margingate.dev, or the URL you set), which forwards it to the model
provider you chose.

- **Your provider key** travels with each call to authenticate with the provider.
  MarginGate uses it for that call only and never stores or logs it.
- **Your MarginGate key** identifies your account and its budgets.
- **An agent name** (the one you set, or one made from Dify's app id) is sent so
  the dashboard can show cost per app.
- **Prompts and answers** pass through to the provider. MarginGate records call
  metadata (model, token counts, cost, timing, status) and stores prompt
  content only if you turn on captures for a key.

- **The model provider** you choose (for example OpenAI, Anthropic, Google Gemini, DeepSeek, xAI or Mistral)
  receives the prompts and returns the answers under its own privacy policy and terms.

The plugin itself stores nothing. MarginGate's full privacy policy:
https://margingate.dev/privacy
