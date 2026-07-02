// B Scout — SSE Service
// Manages EventSource connection with reconnect logic

export class SSEService {
  constructor(url, onMessage, onError) {
    this.url = url;
    this.onMessage = onMessage;
    this.onError = onError;
    this.es = null;
    this.reconnectDelay = 2000;
    this.maxReconnects = 10;
    this.reconnectCount = 0;
    this._closed = false;
  }

  connect() {
    if (this._closed) return;
    this.es = new EventSource(this.url);

    this.es.onmessage = (event) => {
      this.reconnectCount = 0;
      try {
        const data = JSON.parse(event.data);
        console.log('[SSE]', data.type, data.content?.slice(0, 80) || '', data);
        this.onMessage(data);
      } catch {
        // ignore malformed
      }
    };

    this.es.onerror = (err) => {
      if (this._closed) return;
      this.es.close();
      if (this.reconnectCount < this.maxReconnects) {
        this.reconnectCount++;
        const delay = Math.min(this.reconnectDelay * this.reconnectCount, 15000);
        setTimeout(() => this.connect(), delay);
      } else {
        this.onError?.('SSE connection lost after max reconnects');
      }
    };
  }

  close() {
    this._closed = true;
    if (this.es) {
      this.es.close();
      this.es = null;
    }
  }
}
