"use client";

import { useEffect, useState } from "react";

type LlmModel = {
  id: string;
  name: string;
};

type LlmSettings = {
  api_protocol: string;
  api_endpoint: string;
  models_endpoint: string;
  api_key_set?: boolean;
  api_key_preview?: string;
  send_user_agent: boolean;
  models: LlmModel[];
  default_model: string;
  updated_at?: string | null;
};

const emptySettings: LlmSettings = {
  api_protocol: "openai_chat_completions",
  api_endpoint: "https://api.openai.com/v1/chat/completions",
  models_endpoint: "",
  api_key_set: false,
  api_key_preview: "",
  send_user_agent: false,
  models: [{ id: "gpt-4.1-mini", name: "GPT-4.1 mini" }],
  default_model: "gpt-4.1-mini",
  updated_at: null,
};

async function readErrorMessage(response: Response) {
  const text = await response.text();
  try {
    const payload = JSON.parse(text) as { detail?: unknown };
    if (typeof payload.detail === "string") {
      return payload.detail;
    }
  } catch {
    return text || `${response.status} ${response.statusText}`;
  }
  return text || `${response.status} ${response.statusText}`;
}

export default function ModelSettingsPanel({ apiBaseUrl }: { apiBaseUrl: string }) {
  const [settings, setSettings] = useState<LlmSettings>(emptySettings);
  const [apiKey, setApiKey] = useState("");
  const [showKey, setShowKey] = useState(false);
  const [loading, setLoading] = useState(Boolean(apiBaseUrl));
  const [saving, setSaving] = useState(false);
  const [fetchingModels, setFetchingModels] = useState(false);
  const [testingModel, setTestingModel] = useState(false);
  const [message, setMessage] = useState("");

  useEffect(() => {
    if (!apiBaseUrl) {
      setLoading(false);
      setMessage("未配置 A_SHARE_API_BASE_URL，模型设置需要先启动本地 API。");
      return;
    }
    let cancelled = false;
    fetch("/api/llm-settings", { cache: "no-store" })
      .then(async (response) => {
        if (!response.ok) {
          throw new Error(await response.text());
        }
        return response.json() as Promise<LlmSettings>;
      })
      .then((payload) => {
        if (!cancelled) {
          setSettings({ ...emptySettings, ...payload });
          setMessage("");
        }
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          setMessage(error instanceof Error ? error.message : String(error));
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [apiBaseUrl]);

  function update<K extends keyof LlmSettings>(key: K, value: LlmSettings[K]) {
    setSettings((current) => ({ ...current, [key]: value }));
  }

  function updateModel(index: number, patch: Partial<LlmModel>) {
    setSettings((current) => {
      const previousId = current.models[index]?.id;
      return {
        ...current,
        default_model:
          patch.id !== undefined && current.default_model === previousId ? patch.id : current.default_model,
        models: current.models.map((model, modelIndex) => (modelIndex === index ? { ...model, ...patch } : model)),
      };
    });
  }

  function addModel() {
    setSettings((current) => ({
      ...current,
      models: [...current.models, { id: "", name: "" }],
    }));
  }

  function removeModel(index: number) {
    setSettings((current) => {
      const models = current.models.filter((_, modelIndex) => modelIndex !== index);
      return {
        ...current,
        models,
        default_model: models.some((model) => model.id === current.default_model) ? current.default_model : models[0]?.id ?? "",
      };
    });
  }

  async function saveSettings() {
    if (!apiBaseUrl) {
      setMessage("未配置本地 API，无法保存。");
      return;
    }
    setSaving(true);
    setMessage("");
    try {
      const response = await fetch("/api/llm-settings", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          ...settings,
          api_key: apiKey,
          models: settings.models.filter((model) => model.id.trim()),
        }),
      });
      if (!response.ok) {
        throw new Error(await response.text());
      }
      const payload = (await response.json()) as LlmSettings;
      setSettings({ ...emptySettings, ...payload });
      setApiKey("");
      setMessage("模型设置已保存。下一次单票分析会使用这套配置。");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : String(error));
    } finally {
      setSaving(false);
    }
  }

  async function fetchModels() {
    if (!apiBaseUrl) {
      setMessage("未配置本地 API，无法获取模型列表。");
      return;
    }
    if (!apiKey.trim() && !settings.api_key_set) {
      setMessage("请先输入 API Key，或保存一份可用的 API Key 后再获取模型列表。");
      return;
    }
    setFetchingModels(true);
    setMessage("");
    try {
      const response = await fetch("/api/llm-settings/models", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          api_endpoint: settings.api_endpoint,
          models_endpoint: settings.models_endpoint,
          api_key: apiKey,
          send_user_agent: settings.send_user_agent,
          models: settings.models,
          default_model: settings.default_model,
        }),
      });
      if (!response.ok) {
        throw new Error(await readErrorMessage(response));
      }
      const payload = (await response.json()) as { models?: LlmModel[]; source?: string; warning?: string };
      const models = (payload.models ?? []).filter((model) => model.id.trim());
      if (models.length === 0) {
        throw new Error("供应商返回的模型列表为空。");
      }
      setSettings((current) => ({
        ...current,
        models,
        default_model: models.some((model) => model.id === current.default_model) ? current.default_model : models[0].id,
      }));
      setMessage(
        payload.source === "preset_fallback"
          ? `已载入 ${models.length} 个模型候选（本地预设兜底）。${payload.warning ?? "请确认默认模型后保存。"}`
          : `已获取 ${models.length} 个模型，请确认默认模型后保存。`,
      );
    } catch (error) {
      setMessage(error instanceof Error ? error.message : String(error));
    } finally {
      setFetchingModels(false);
    }
  }

  async function testConnection() {
    if (!apiBaseUrl) {
      setMessage("未配置本地 API，无法测试模型连接。");
      return;
    }
    if (!apiKey.trim() && !settings.api_key_set) {
      setMessage("请先输入 API Key，或保存一份可用的 API Key 后再测试。");
      return;
    }
    if (!settings.default_model.trim()) {
      setMessage("请先选择或填写默认模型。");
      return;
    }
    setTestingModel(true);
    setMessage("正在测试模型连接...");
    try {
      const response = await fetch("/api/llm-settings/test", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          api_endpoint: settings.api_endpoint,
          api_key: apiKey,
          default_model: settings.default_model,
          send_user_agent: settings.send_user_agent,
        }),
      });
      if (!response.ok) {
        throw new Error(await readErrorMessage(response));
      }
      const payload = (await response.json()) as { reply?: string; model?: string; endpoint?: string };
      setMessage(`模型连接成功：${payload.model ?? settings.default_model} 回复「${payload.reply ?? "OK"}」。`);
    } catch (error) {
      setMessage(error instanceof Error ? `模型连接失败：${error.message}` : String(error));
    } finally {
      setTestingModel(false);
    }
  }

  return (
    <section className="model-settings">
      <div className="settings-head">
        <div>
          <p className="eyebrow">Provider</p>
          <h2>模型设置</h2>
        </div>
        <div className="settings-actions">
          <button className="settings-test" type="button" onClick={testConnection} disabled={testingModel || loading}>
            {testingModel ? "测试中..." : "测试连接"}
          </button>
          <button className="settings-save" type="button" onClick={saveSettings} disabled={saving || loading}>
            {saving ? "保存中..." : "保存设置"}
          </button>
        </div>
      </div>

      <label className="settings-field">
        <span>API 协议</span>
        <select value={settings.api_protocol} onChange={(event) => update("api_protocol", event.target.value)}>
          <option value="openai_chat_completions">OpenAI Completions</option>
        </select>
        <small>选择与供应商 API 兼容的协议类型。大多数供应商使用 OpenAI Completions 格式。</small>
      </label>

      <label className="settings-field">
        <span>API 端点</span>
        <input
          value={settings.api_endpoint}
          onChange={(event) => update("api_endpoint", event.target.value)}
          placeholder="https://api.openai.com/v1/chat/completions"
        />
        <small>供应商的 API 端点地址。可以填 /v1，也可以填完整 /chat/completions 或 /chat 地址。</small>
      </label>

      <label className="settings-field">
        <span>模型列表端点（可选）</span>
        <input
          value={settings.models_endpoint}
          onChange={(event) => update("models_endpoint", event.target.value)}
          placeholder="留空自动尝试；例如 https://api.openai.com/v1/models"
        />
        <small>如果供应商的模型列表接口不是标准 /models，在这里填完整地址；留空会自动尝试多个常见地址。</small>
      </label>

      <label className="settings-field">
        <span>API Key</span>
        <div className="secret-row">
          <input
            type={showKey ? "text" : "password"}
            value={apiKey}
            onChange={(event) => setApiKey(event.target.value)}
            placeholder={settings.api_key_set ? `已保存 ${settings.api_key_preview}，留空则保留` : "输入 API Key"}
          />
          <button type="button" onClick={() => setShowKey((value) => !value)}>
            {showKey ? "隐藏" : "显示"}
          </button>
        </div>
      </label>

      <div className="settings-toggle">
        <div>
          <strong>发送 User-Agent</strong>
          <p>部分供应商需要浏览器 User-Agent 才能正常访问。</p>
        </div>
        <button
          className={settings.send_user_agent ? "toggle is-on" : "toggle"}
          type="button"
          onClick={() => update("send_user_agent", !settings.send_user_agent)}
          aria-pressed={settings.send_user_agent}
        >
          <span />
        </button>
      </div>

      <div className="model-list-head">
        <div>
          <strong>模型列表</strong>
          <p>模型 ID 用于 API 调用，显示名称用于界面展示。</p>
        </div>
        <div>
          <button type="button" onClick={fetchModels} disabled={fetchingModels || loading}>
            {fetchingModels ? "获取中..." : "获取模型列表"}
          </button>
          <button type="button" onClick={addModel}>
            + 添加模型
          </button>
        </div>
      </div>

      <div className="model-list">
        {settings.models.map((model, index) => (
          <article className="model-card" key={`${index}-${model.id}`}>
            <label className="default-model">
              <input
                type="radio"
                name="default_model"
                checked={settings.default_model === model.id}
                onChange={() => update("default_model", model.id)}
              />
              <span>默认模型</span>
            </label>
            <label>
              <span>模型 ID</span>
              <input value={model.id} onChange={(event) => updateModel(index, { id: event.target.value })} />
            </label>
            <label>
              <span>显示名称</span>
              <input value={model.name} onChange={(event) => updateModel(index, { name: event.target.value })} />
            </label>
            <button className="delete-model" type="button" onClick={() => removeModel(index)} aria-label="删除模型">
              删除
            </button>
            <details>
              <summary>高级选项</summary>
              <p>当前版本使用统一温度 0.2 和兼容 Chat Completions 的请求体。</p>
            </details>
          </article>
        ))}
      </div>

      {message && <p className="settings-message">{message}</p>}
    </section>
  );
}
