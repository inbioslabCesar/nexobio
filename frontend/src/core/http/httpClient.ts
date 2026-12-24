import { env } from '@/core/config/env'

type RequestOptions = {
  headers?: Record<string, string>
}

export class HttpClient {
  async get<T>(path: string, options: RequestOptions = {}): Promise<T> {
    const response = await fetch(`${env.apiUrl}${path}`, {
      headers: options.headers,
    })
    return this.handleResponse<T>(response)
  }

  async post<T>(path: string, payload: unknown, options: RequestOptions = {}): Promise<T> {
    const response = await fetch(`${env.apiUrl}${path}`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(options.headers ?? {}),
      },
      body: JSON.stringify(payload),
    })
    return this.handleResponse<T>(response)
  }

  private async handleResponse<T>(response: Response): Promise<T> {
    if (!response.ok) {
      const body = await response.text()
      throw new Error(body || `Request failed with status ${response.status}`)
    }

    return (await response.json()) as T
  }
}
