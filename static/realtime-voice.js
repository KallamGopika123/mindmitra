/* MindMitra OpenAI Realtime WebRTC + Simulated Preview Voice Client.
 * Security invariants:
 * - Never receives or stores a permanent OpenAI server key.
 * - Uses only short-lived ephemeral client secrets minted by POST /api/voice/realtime-token.
 * - Fails closed if server-side sideband monitoring cannot attach or detects a safety event.
 * - Never persists raw audio or transcripts; clears ephemeral captions when a session ends.
 */
(function (global) {
  'use strict';

  function formatDuration(seconds) {
    const safe = Math.max(0, Math.floor(seconds || 0));
    const mm = String(Math.floor(safe / 60)).padStart(2, '0');
    const ss = String(safe % 60).padStart(2, '0');
    return `${mm}:${ss}`;
  }

  function extractCallIdFromLocation(locationHeader) {
    if (!locationHeader || typeof locationHeader !== 'string') return '';
    const cleaned = locationHeader.split('?')[0].trim().replace(/\/+$/, '');
    const parts = cleaned.split('/');
    return parts[parts.length - 1] || '';
  }

  function createEmptyVoiceState() {
    return {
      mode: 'idle',
      phase: 'idle', // idle | connecting | listening | speaking | muted | reconnecting | ended | crisis | error
      muted: false,
      micActive: false,
      startedAt: null,
      elapsedSeconds: 0,
      timerId: null,
      pollId: null,
      simTimers: [],
      pc: null,
      dc: null,
      stream: null,
      audioEl: null,
      sessionId: null,
      monitorNonce: null,
      monitoringRequired: true,
      maxDurationSeconds: 600,
      closed: false,
      terminal: false,
      token: null,
    };
  }

  function MindMitraVoiceController(options) {
    this.translate = options.translate;
    this.getCrisisText = options.getCrisisText;
    this.onStateChange = options.onStateChange || function () {};
    this.onCaption = options.onCaption || function () {};
    this.onClearCaptions = options.onClearCaptions || function () {};
    this.onCrisis = options.onCrisis || function () {};
    this.state = createEmptyVoiceState();
  }

  MindMitraVoiceController.prototype._emit = function (statusKey) {
    this.onStateChange({
      mode: this.state.mode,
      phase: this.state.phase,
      muted: this.state.muted,
      micActive: this.state.micActive,
      elapsed: formatDuration(this.state.elapsedSeconds),
      statusKey: statusKey || '',
    });
  };

  MindMitraVoiceController.prototype._startTimer = function () {
    this._stopTimer();
    this.state.startedAt = Date.now();
    this.state.elapsedSeconds = 0;
    this.state.timerId = global.setInterval(() => {
      if (this.state.closed || this.state.startedAt === null) return;
      this.state.elapsedSeconds = Math.floor((Date.now() - this.state.startedAt) / 1000);
      if (this.state.elapsedSeconds >= this.state.maxDurationSeconds) {
        this.stop('voice_session_timeout', 'ended');
        return;
      }
      this._emit('');
    }, 1000);
  };

  MindMitraVoiceController.prototype._stopTimer = function () {
    if (this.state.timerId !== null) {
      global.clearInterval(this.state.timerId);
      this.state.timerId = null;
    }
  };

  MindMitraVoiceController.prototype._stopPolling = function () {
    if (this.state.pollId !== null) {
      global.clearInterval(this.state.pollId);
      this.state.pollId = null;
    }
  };

  MindMitraVoiceController.prototype._clearSimTimers = function () {
    for (const id of this.state.simTimers) global.clearTimeout(id);
    this.state.simTimers = [];
  };

  MindMitraVoiceController.prototype._releaseMedia = function () {
    const s = this.state;
    if (s.dc) {
      try { s.dc.close(); } catch (_) {}
      s.dc = null;
    }
    if (s.pc) {
      try { s.pc.close(); } catch (_) {}
      s.pc = null;
    }
    if (s.stream) {
      s.stream.getTracks().forEach(track => {
        try { track.stop(); } catch (_) {}
      });
      s.stream = null;
    }
    if (s.audioEl) {
      try {
        s.audioEl.pause();
        s.audioEl.srcObject = null;
      } catch (_) {}
      if (s.audioEl.parentNode) s.audioEl.parentNode.removeChild(s.audioEl);
      s.audioEl = null;
    }
    s.micActive = false;
  };

  MindMitraVoiceController.prototype._triggerCrisisStop = function (overrideText) {
    if (this.state.terminal) return;
    this.state.terminal = true;
    this.state.closed = true;
    this._stopTimer();
    this._stopPolling();
    this._clearSimTimers();
    this._releaseMedia();
    this.onClearCaptions();
    this.state.phase = 'crisis';
    this.state.muted = false;
    this._emit('voice_crisis_stopped');
    this.onCrisis(overrideText || this.getCrisisText());
  };

  MindMitraVoiceController.prototype.startPreview = function () {
    this.stop(null, 'idle', true);
    const s = this.state = createEmptyVoiceState();
    s.mode = 'preview';
    s.phase = 'connecting';
    s.maxDurationSeconds = 180;
    this.onClearCaptions();
    this._emit('voice_connecting');

    const t1 = global.setTimeout(() => {
      if (s.closed) return;
      s.phase = 'listening';
      s.micActive = true;
      this._startTimer();
      this._emit('voice_ready');
    }, 600);
    s.simTimers.push(t1);
  };

  MindMitraVoiceController.prototype.simulateTurn = function () {
    const s = this.state;
    if (s.mode !== 'preview' || s.closed) return;
    this._clearSimTimers();
    s.phase = 'listening';
    s.muted = false;
    this._emit('voice_listening');
    this.onCaption('voice_you', this.translate('voice_preview_user_sample'));

    const t1 = global.setTimeout(() => {
      if (s.closed) return;
      s.phase = 'speaking';
      this._emit('voice_replying');
      this.onCaption('voice_ai', this.translate('voice_preview_ai_sample'));
    }, 650);
    const t2 = global.setTimeout(() => {
      if (s.closed) return;
      s.phase = s.muted ? 'muted' : 'listening';
      this._emit(s.muted ? 'voice_muted' : 'voice_ready');
    }, 2900);
    s.simTimers.push(t1, t2);
  };

  MindMitraVoiceController.prototype.simulateCrisisStop = function () {
    if (this.state.mode !== 'preview' || this.state.closed) return;
    this._triggerCrisisStop(this.getCrisisText());
  };

  MindMitraVoiceController.prototype.toggleMute = function () {
    const s = this.state;
    if (s.closed || (s.phase !== 'listening' && s.phase !== 'speaking' && s.phase !== 'muted')) return;
    s.muted = !s.muted;
    if (s.stream) {
      s.stream.getAudioTracks().forEach(track => { track.enabled = !s.muted; });
    }
    if (s.phase !== 'speaking') {
      s.phase = s.muted ? 'muted' : 'listening';
    }
    this._emit(s.muted ? 'voice_muted' : 'voice_listening');
  };

  MindMitraVoiceController.prototype._postJson = async function (url, payload, timeoutMs) {
    const ctrl = new AbortController();
    const timer = global.setTimeout(() => ctrl.abort(), timeoutMs || 15000);
    try {
      const response = await fetch(url, {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
        signal: ctrl.signal,
      });
      let data = {};
      try { data = await response.json(); } catch (_) {}
      return { ok: response.ok, status: response.status, data };
    } finally {
      global.clearTimeout(timer);
    }
  };

  MindMitraVoiceController.prototype._exchangeSdpWithRetry = async function (callsUrl, clientSecret, offerSdp) {
    for (let attempt = 0; attempt < 2; attempt++) {
      const ctrl = new AbortController();
      const timer = global.setTimeout(() => ctrl.abort(), 15000);
      try {
        const res = await fetch(callsUrl, {
          method: 'POST',
          headers: {
            Authorization: `Bearer ${clientSecret}`,
            'Content-Type': 'application/sdp',
          },
          body: offerSdp,
          signal: ctrl.signal,
        });
        if (!res.ok) {
          if (res.status >= 500 && attempt === 0) {
            this.state.phase = 'reconnecting';
            this._emit('voice_reconnecting');
            continue;
          }
          throw new Error(`sdp_${res.status}`);
        }
        const answerSdp = await res.text();
        const callId = extractCallIdFromLocation(res.headers.get('Location'));
        return { answerSdp, callId };
      } catch (err) {
        if (attempt === 0 && !this.state.closed) {
          this.state.phase = 'reconnecting';
          this._emit('voice_reconnecting');
          continue;
        }
        throw err;
      } finally {
        global.clearTimeout(timer);
      }
    }
    throw new Error('sdp_failed');
  };

  MindMitraVoiceController.prototype._handleRealtimeEvent = async function (raw) {
    let event;
    try { event = JSON.parse(raw); } catch (_) { return; }
    if (!event || typeof event !== 'object' || this.state.closed) return;

    const type = event.type || '';
    if (type === 'input_audio_buffer.speech_started') {
      if (!this.state.muted) {
        this.state.phase = 'listening';
        this._emit('voice_listening');
      }
    } else if (type === 'output_audio_buffer.started' || type === 'response.audio.delta') {
      if (this.state.phase !== 'speaking') {
        this.state.phase = 'speaking';
        this._emit('voice_replying');
      }
    } else if (type === 'output_audio_buffer.stopped' || type === 'response.done') {
      this.state.phase = this.state.muted ? 'muted' : 'listening';
      this._emit(this.state.muted ? 'voice_muted' : 'voice_ready');
    } else if (
      type === 'conversation.item.input_audio_transcription.completed' ||
      type === 'response.audio_transcript.done' ||
      type === 'response.output_audio_transcript.done'
    ) {
      const text = typeof event.transcript === 'string' ? event.transcript.trim() : '';
      if (!text) return;
      const role = type === 'conversation.item.input_audio_transcription.completed' ? 'user' : 'assistant';
      // Defense-in-depth safety scan before displaying live caption
      if (this.state.sessionId && this.state.monitorNonce) {
        try {
          const check = await this._postJson('/api/voice/monitor/check', {
            session_id: this.state.sessionId,
            monitor_nonce: this.state.monitorNonce,
            role,
            text,
          }, 6000);
          if (check.data && check.data.status === 'crisis_stopped') {
            this._triggerCrisisStop(check.data.safety_text);
            return;
          }
          if (check.data && check.data.status === 'turn_limit') {
            this.stop('voice_turn_limit', 'ended');
            return;
          }
        } catch (_) {
          // Fail closed if safety verification fails during an active live session
          if (this.state.monitoringRequired) {
            this.stop('voice_monitoring_unavailable', 'error');
            return;
          }
        }
      }
      this.onCaption(role === 'user' ? 'voice_you' : 'voice_ai', text);
    } else if (type === 'error') {
      this.stop('voice_processing_error', 'error');
    }
  };

  MindMitraVoiceController.prototype._startMonitorPolling = function () {
    this._stopPolling();
    const s = this.state;
    if (!s.sessionId || !s.monitorNonce) return;
    s.pollId = global.setInterval(async () => {
      if (s.closed || !s.sessionId) return;
      try {
        const res = await this._postJson('/api/voice/monitor/status', {
          session_id: s.sessionId,
          monitor_nonce: s.monitorNonce,
        }, 5000);
        if (!res.ok) {
          if (s.monitoringRequired) this.stop('voice_monitoring_unavailable', 'error');
          return;
        }
        const status = res.data.status;
        if (status === 'crisis_stopped') {
          this._triggerCrisisStop(res.data.safety_text);
        } else if (status === 'turn_limit') {
          this.stop('voice_turn_limit', 'ended');
        } else if (status === 'session_timeout') {
          this.stop('voice_session_timeout', 'ended');
        } else if (status === 'monitoring_unavailable' || status === 'terminated') {
          this.stop('voice_monitoring_unavailable', 'error');
        }
      } catch (_) {
        if (s.monitoringRequired) this.stop('voice_monitoring_unavailable', 'error');
      }
    }, 1500);
  };

  MindMitraVoiceController.prototype.startLive = async function (token) {
    if (!global.isSecureContext && !['localhost', '127.0.0.1'].includes(global.location.hostname)) {
      this.state.phase = 'error';
      this._emit('voice_secure_context');
      return;
    }
    if (!global.navigator.mediaDevices || !global.navigator.mediaDevices.getUserMedia || !global.RTCPeerConnection) {
      this.state.phase = 'error';
      this._emit('voice_unsupported');
      return;
    }

    this.stop(null, 'idle', true);
    const s = this.state = createEmptyVoiceState();
    s.mode = 'live';
    s.token = token;
    s.phase = 'connecting';
    this.onClearCaptions();
    this._emit('voice_connecting');

    // 1. Record explicit affirmative consent on backend
    try {
      const consentRes = await this._postJson('/api/voice-consent', { token, consent: true });
      if (!consentRes.ok) {
        this.stop('voice_session_invalid', 'error');
        return;
      }
    } catch (_) {
      this.stop('voice_processing_error', 'error');
      return;
    }

    // 2. Request microphone permission
    try {
      s.stream = await global.navigator.mediaDevices.getUserMedia({
        audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      });
      s.micActive = true;
    } catch (_) {
      this.stop('voice_mic_error', 'error');
      return;
    }

    // 3. Mint short-lived ephemeral OpenAI Realtime client secret from backend
    let secret;
    try {
      const tokenRes = await this._postJson('/api/voice/realtime-token', { token, consent: true });
      if (!tokenRes.ok) {
        const key = tokenRes.status === 429 ? 'voice_rate_limited' : (tokenRes.data.error || 'voice_processing_error');
        this.stop(key, 'error');
        return;
      }
      secret = tokenRes.data;
    } catch (_) {
      this.stop('voice_processing_error', 'error');
      return;
    }

    s.sessionId = secret.session_id;
    s.monitorNonce = secret.monitor_nonce;
    s.monitoringRequired = Boolean(secret.monitoring_required);
    s.maxDurationSeconds = Number(secret.max_duration_seconds) || 600;

    // 4. Establish WebRTC PeerConnection directly to OpenAI Realtime
    try {
      const pc = new global.RTCPeerConnection();
      s.pc = pc;
      const audioEl = global.document.createElement('audio');
      audioEl.autoplay = true;
      audioEl.playsInline = true;
      audioEl.muted = false;
      audioEl.volume = 1.0;
      audioEl.setAttribute('aria-hidden', 'true');
      audioEl.style.display = 'none';
      global.document.body.appendChild(audioEl);
      s.audioEl = audioEl;

      pc.ontrack = event => {
        if (!s.audioEl) return;
        if (event.streams && event.streams[0]) {
          s.audioEl.srcObject = event.streams[0];
        } else if (event.track && global.MediaStream) {
          s.audioEl.srcObject = new global.MediaStream([event.track]);
        }
        const playPromise = s.audioEl.play && s.audioEl.play();
        if (playPromise && typeof playPromise.catch === 'function') {
          playPromise.catch(() => this._emit('voice_audio_error'));
        }
      };
      pc.onconnectionstatechange = () => {
        if (s.closed) return;
        if (pc.connectionState === 'failed' || pc.connectionState === 'closed') {
          this.stop('voice_disconnected', 'error');
        }
      };

      s.stream.getTracks().forEach(track => pc.addTrack(track, s.stream));
      const dc = pc.createDataChannel('oai-events');
      s.dc = dc;
      dc.onmessage = event => {
        if (typeof event.data === 'string') this._handleRealtimeEvent(event.data);
      };

      const offer = await pc.createOffer();
      await pc.setLocalDescription(offer);

      const { answerSdp, callId } = await this._exchangeSdpWithRetry(
        secret.calls_url,
        secret.client_secret,
        offer.sdp
      );

      // 5. Attach server-side sideband safety monitor (fail closed if required and unavailable)
      if (s.monitoringRequired) {
        const monRes = await this._postJson('/api/voice/monitor/start', {
          session_id: s.sessionId,
          monitor_nonce: s.monitorNonce,
          call_id: callId,
        }, 10000);
        if (!monRes.ok) {
          this.stop('voice_monitoring_unavailable', 'error');
          return;
        }
      }

      await pc.setRemoteDescription({ type: 'answer', sdp: answerSdp });
      s.phase = 'listening';
      this._startTimer();
      this._startMonitorPolling();
      this._emit('voice_ready');
    } catch (_) {
      this.stop('voice_processing_error', 'error');
    }
  };

  MindMitraVoiceController.prototype.stop = function (statusKey, finalPhase, silent) {
    const s = this.state;
    const hadLiveSession = s.mode === 'live' && s.sessionId && s.monitorNonce;
    const sid = s.sessionId;
    const nonce = s.monitorNonce;

    s.closed = true;
    this._stopTimer();
    this._stopPolling();
    this._clearSimTimers();
    this._releaseMedia();
    s.sessionId = null;
    s.monitorNonce = null;

    if (hadLiveSession) {
      this._postJson('/api/voice/monitor/stop', { session_id: sid, monitor_nonce: nonce }, 4000).catch(() => {});
    }

    s.phase = finalPhase || 'ended';
    s.muted = false;
    if (!silent) {
      this._emit(statusKey === undefined ? 'voice_session_ended' : statusKey);
    }
  };

  global.MindMitraVoice = {
    MindMitraVoiceController,
    formatDuration,
    extractCallIdFromLocation,
  };
})(window);
