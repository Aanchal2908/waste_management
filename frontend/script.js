const state = {
  points: 120,
  actions: 0,
  listening: false,
  voiceEnabled: true,
  stream: null,
  recognition: null,
  lastCategory: null
};

const wasteCatalog = [
  { key: 'Plastic', emoji: '♧', item: 'Plastic Bottle', bin: 'RECYCLABLE / DRY WASTE', points: 10, action: 'Empty the bottle, rinse it if needed, and place it with recyclable or dry waste.', response: 'That looks like a plastic bottle. Empty it, then place it in recyclable or dry waste.' },
  { key: 'Paper', emoji: '▤', item: 'Paper Packaging', bin: 'PAPER RECYCLING', points: 5, action: 'Keep it clean and dry, then place it in the paper recycling stream.', response: 'That paper can be recycled. Keep it clean and dry before placing it in paper recycling.' },
  { key: 'Organic', emoji: '✿', item: 'Organic Food Waste', bin: 'COMPOST / ORGANIC', points: 5, action: 'Separate it from packaging and place it in your compost or organic waste bin.', response: 'That is organic waste. Separate it from packaging and send it to compost or organic collection.' },
  { key: 'Glass', emoji: '◈', item: 'Glass Jar', bin: 'GLASS RECYCLING', points: 10, action: 'Empty and rinse it. Keep broken glass separate and handle it carefully.', response: 'That glass jar belongs in glass recycling. Empty and rinse it first.' },
  { key: 'Metal', emoji: '▣', item: 'Aluminium Can', bin: 'RECYCLABLE / METAL', points: 10, action: 'Empty it, give it a quick rinse, and place it with recyclable metal.', response: 'That can is recyclable metal. Empty and rinse it before disposal.' },
  { key: 'E-waste', emoji: '⚡', item: 'Electronic Device', bin: 'AUTHORIZED E-WASTE POINT', points: 20, warning: true, action: 'Do not place this in a regular bin. Take it to an authorized e-waste collection point.', response: 'Wait. This needs special handling. Do not place electronics in a regular bin; take them to an authorized e-waste point.' }
];

const $ = (id) => document.getElementById(id);
const dustbin = $('dustbin');

function showDustbinState(nextState, message, status) {
  dustbin.dataset.state = nextState;
  $('assistantMessage').textContent = message;
  $('stateText').textContent = nextState === 'thinking' ? 'PROCESSING...' : nextState.toUpperCase();
  $('assistantStatus').textContent = status || (nextState === 'listening' ? 'I’m listening...' : 'Listening for your next question');
}

function addChatMessage(type, text) {
  const wrapper = document.createElement('div');
  wrapper.className = `chat-message ${type}`;
  wrapper.innerHTML = `<span class="chat-avatar">${type === 'user' ? '●' : '✦'}</span><div><span class="chat-name">${type === 'user' ? 'YOU' : 'ECOBIN AI'} <time>NOW</time></span><p></p></div>`;
  wrapper.querySelector('p').textContent = text;
  $('chatList').appendChild(wrapper);
  $('conversationCount').textContent = String($('chatList').children.length).padStart(2, '0');
  wrapper.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

// function speakResponse(text) {
//   if (!state.voiceEnabled || !('speechSynthesis' in window)) return;
//   window.speechSynthesis.cancel();
//   const utterance = new SpeechSynthesisUtterance(text);
//   utterance.rate = 0.95;
//   utterance.pitch = 1.04;
//   utterance.onstart = () => showDustbinState('speaking', text, 'EcoBin is speaking...');
//   utterance.onend = () => showDustbinState('idle', text, 'Listening for your next question');
//   window.speechSynthesis.speak(utterance);
// }
function speakResponse(text) {

    if (!("speechSynthesis" in window)) {
        console.log("Speech synthesis not supported");
        return;
    }

    window.speechSynthesis.cancel();

    const utterance = new SpeechSynthesisUtterance(text);

    utterance.lang = "en-US";
    utterance.rate = 0.95;
    utterance.pitch = 1.05;
    utterance.volume = 1;

    utterance.onstart = () => {
        console.log("EcoBin started speaking");

        showDustbinState(
            "speaking",
            text,
            "EcoBin is speaking..."
        );
    };

    utterance.onend = () => {
        console.log("EcoBin finished speaking");

        showDustbinState(
            "idle",
            text,
            "Listening for your next question"
        );
    };

    utterance.onerror = (event) => {
        console.error("Speech synthesis error:", event);
    };

    window.speechSynthesis.speak(utterance);
}

// function handleUserSpeech(text) {
//   const cleanText = text.trim();
//   if (!cleanText) return;
//   addChatMessage('user', cleanText);
//   showDustbinState('thinking', 'Hmm... let me check that.', 'Thinking about the best answer...');
//   window.setTimeout(() => {
//     const lower = cleanText.toLowerCase();
//     const match = wasteCatalog.find((waste) => lower.includes(waste.key.toLowerCase()) || lower.includes(waste.item.toLowerCase().split(' ')[0].toLowerCase()));
//     const response = match ? match.response : 'Show me the item or tell me what it is made of. I can help you find the right bin.';
//     addChatMessage('ecobin', response);
//     showDustbinState(match?.warning ? 'warning' : 'speaking', response, match?.warning ? 'Special handling required' : 'EcoBin is speaking...');
//     speakResponse(response);
//   }, 650);
// }
function handleUserSpeech(text) {
    const cleanText = text.trim();

    if (!cleanText) return;

    console.log("User said:", cleanText);

    // Show user's message
    addChatMessage("user", cleanText);

    // Dustbin thinks
    showDustbinState(
        "thinking",
        "Hmm... let me check that.",
        "Thinking..."
    );

    setTimeout(() => {

        const lower = cleanText.toLowerCase();

        // Find matching waste
        const match = wasteCatalog.find(waste =>
            lower.includes(waste.key.toLowerCase()) ||
            lower.includes(waste.item.toLowerCase().split(" ")[0].toLowerCase())
        );

        let response;

        if (match) {
            response = match.response;
        } else {
            response =
                "I can help you with that. Tell me what type of waste you have, such as plastic, paper, organic waste or e-waste.";
        }

        console.log("EcoBin response:", response);

        // Show response in chat
        addChatMessage("ecobin", response);

        // Show response in dustbin speech bubble
        showDustbinState(
            match?.warning ? "warning" : "speaking",
            response,
            match?.warning
                ? "Special handling required"
                : "EcoBin is speaking..."
        );

        // 🔊 SPEAK THE RESPONSE
        speakResponse(response);

    }, 700);
}

// function startVoiceRecognition() {
//   const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
//   if (!Recognition) {
//     handleUserSpeech('What should I do with this bottle?');
//     $('assistantStatus').textContent = 'Voice preview simulated - browser speech API unavailable';
//     return;
//   }
//   if (state.listening) { state.recognition.stop(); return; }
//   state.recognition = new Recognition();
//   state.recognition.lang = 'en-US';
//   state.recognition.interimResults = false;
//   state.recognition.onstart = () => { state.listening = true; $('talkLabel').textContent = 'Listening...'; showDustbinState('listening', 'I’m listening... tell me about your waste.', 'Listening for your voice...'); };
//   state.recognition.onresult = (event) => handleUserSpeech(event.results[0][0].transcript);
//   state.recognition.onerror = () => { state.listening = false; $('talkLabel').textContent = 'Talk to EcoSort'; showDustbinState('idle', 'I couldn’t catch that. Try again or use the scanner.', 'Ready when you are'); };
//   state.recognition.onend = () => { state.listening = false; $('talkLabel').textContent = 'Talk to EcoSort'; };
//   state.recognition.start();
// }
function startVoiceRecognition() {
    const Recognition =
        window.SpeechRecognition ||
        window.webkitSpeechRecognition;

    if (!Recognition) {
        addChatMessage(
            'ecobin',
            'Sorry, voice recognition is not supported in this browser. Please use Chrome or Edge.'
        );
        return;
    }

    // Stop if already listening
    if (state.listening && state.recognition) {
        state.recognition.stop();
        return;
    }

    state.recognition = new Recognition();

    state.recognition.lang = 'en-US';
    state.recognition.continuous = false;
    state.recognition.interimResults = false;
    state.recognition.maxAlternatives = 1;

    state.recognition.onstart = () => {
        state.listening = true;

        $('talkLabel').textContent = 'Listening...';

        showDustbinState(
            'listening',
            'I’m listening... Tell me about your waste.',
            'Listening for your voice...'
        );
    };

    state.recognition.onresult = (event) => {
        const transcript =
            event.results[0][0].transcript;

        console.log('User said:', transcript);

        state.listening = false;
        $('talkLabel').textContent = 'Talk to EcoSort';

        handleUserSpeech(transcript);
    };

    state.recognition.onerror = (event) => {
        console.error('Speech recognition error:', event.error);

        state.listening = false;
        $('talkLabel').textContent = 'Talk to EcoSort';

        let message = 'I could not hear you. Please try again.';

        if (event.error === 'not-allowed') {
            message = 'Microphone permission was blocked. Please allow microphone access.';
        }

        if (event.error === 'no-speech') {
            message = 'I did not hear anything. Please speak again.';
        }

        showDustbinState(
            'idle',
            message,
            'Ready when you are'
        );
    };

    state.recognition.onend = () => {
        state.listening = false;
        $('talkLabel').textContent = 'Talk to EcoSort';
    };

    try {
        state.recognition.start();
    } catch (error) {
        console.error('Could not start speech recognition:', error);
    }
}

async function initializeCamera() {
  if (state.stream) {
    state.stream.getTracks().forEach((track) => track.stop());
    state.stream = null;
    $('cameraFeed').srcObject = null;
    $('cameraFrame').classList.remove('active');
    $('cameraButton').innerHTML = '<span>◉</span> Start Camera';
    $('cameraResolution').textContent = 'NO SIGNAL';
    return;
  }
  if (!navigator.mediaDevices?.getUserMedia) {
    $('analysisText').textContent = 'Camera access is unavailable. Demo detection is still ready.';
    return;
  }
  try {
    state.stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' }, audio: false });
    $('cameraFeed').srcObject = state.stream;
    $('cameraFrame').classList.add('active');
    $('cameraButton').innerHTML = '<span>■</span> Stop Camera';
    $('cameraResolution').textContent = 'LIVE FEED';
  } catch (error) {
    $('analysisText').textContent = 'Camera permission was declined. Try demo detection instead.';
  }
}

// Replace this demo selector with a real computer-vision model/API response later.
async function detectWaste() {

  // Make sure camera is running
  if (!state.stream) {
    $('analysisText').textContent =
      'Please start the camera first.';
    showDustbinState(
      'idle',
      'Please start the camera and show me the waste.',
      'Camera required'
    );
    return;
  }

  $('cameraFrame').classList.add('scanning');
  $('analysisStatus').classList.add('busy');

  const steps = [
    'Capturing image...',
    'Analyzing waste with AI...',
    'Identifying material...',
    'Checking disposal method...'
  ];

  let step = 0;
  $('analysisText').textContent = steps[step];

  const interval = window.setInterval(() => {
    step++;

    if (step < steps.length) {
      $('analysisText').textContent = steps[step];
    }
  }, 700);


  try {

    // --------------------------------
    // CREATE IMAGE FROM CAMERA
    // --------------------------------

    const video = $('cameraFeed');

    const canvas = document.createElement('canvas');

    canvas.width = video.videoWidth || 640;
    canvas.height = video.videoHeight || 480;

    const ctx = canvas.getContext('2d');

    ctx.drawImage(
      video,
      0,
      0,
      canvas.width,
      canvas.height
    );


    // --------------------------------
    // CONVERT TO IMAGE FILE
    // --------------------------------

    const blob = await new Promise(resolve => {
      canvas.toBlob(
        resolve,
        'image/jpeg',
        0.85
      );
    });


    // --------------------------------
    // SEND IMAGE TO FLASK
    // --------------------------------

    const formData = new FormData();

    formData.append(
      'image',
      blob,
      'camera_capture.jpg'
    );


    const response = await fetch(
      'http://127.0.0.1:5000/detect-waste',
      {
        method: 'POST',
        body: formData
      }
    );


    const result = await response.json();


    // --------------------------------
    // CHECK BACKEND ERROR
    // --------------------------------

    if (!response.ok) {

      throw new Error(
        result.error ||
        'Waste detection failed'
      );
    }


    // --------------------------------
    // SHOW RESULT
    // --------------------------------

    window.clearInterval(interval);

    $('cameraFrame').classList.remove('scanning');
    $('analysisStatus').classList.remove('busy');

    showWasteResult(result);


  } catch (error) {

    window.clearInterval(interval);

    $('cameraFrame').classList.remove('scanning');
    $('analysisStatus').classList.remove('busy');

    console.error(
      'Waste detection error:',
      error
    );


    $('analysisText').textContent =
      'AI detection failed. Please try again.';


    showDustbinState(
      'idle',
      'I could not analyze that image. Please try again with a clearer view of the waste.',
      'Detection failed'
    );
  }
}

function formatWasteLabel(value) {
  return String(value || 'Unknown').replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function categoryColourClass(wasteCategory) {
  const categoryClasses = {
    WET_WASTE: 'category-wet',
    DRY_WASTE: 'category-dry',
    RECYCLABLE_WASTE: 'category-recyclable',
    E_WASTE: 'category-ewaste',
    HAZARDOUS_WASTE: 'category-hazardous',
    UNKNOWN: 'category-unknown'
  };

  return categoryClasses[wasteCategory] || 'category-unknown';
}

function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, (character) => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;'
  })[character]);
}

function showWasteResult(result) {
  if (result.waste_category) {
    const wasteCategory = result.waste_category;
    const isUnknown = wasteCategory === 'UNKNOWN';
    const categoryClass = categoryColourClass(wasteCategory);
    const confidence = Number(result.confidence);
    const confidenceText = Number.isFinite(confidence) ? `${Math.round(confidence * 100)}%` : 'Unknown';
    const detectedItem = result.detected_item || result.item || 'Unknown item';
    const disposalInstruction = result.disposal_instruction || result.action || 'Please check local disposal guidance.';

    state.lastCategory = result.key;
    $('resultArea').innerHTML = `<article class="result-card ${categoryClass} ${result.warning ? 'is-warning' : ''}"><div class="result-head"><span class="result-emoji">${result.emoji || ''}</span><div><small>${isUnknown ? 'NEEDS A CLEARER SCAN' : 'DETECTED ITEM'}</small><h3>${escapeHtml(detectedItem)}</h3></div></div><div class="result-info result-info--categorization"><div><span>CATEGORY</span><strong>${escapeHtml(formatWasteLabel(wasteCategory))}</strong></div><div><span>RECOMMENDED BIN</span><strong>${escapeHtml(formatWasteLabel(result.recommended_bin || result.bin))}</strong></div><div><span>CONFIDENCE</span><strong>${confidenceText}</strong></div></div><p class="result-action"><strong>How to Dispose:</strong> ${escapeHtml(disposalInstruction)}</p><span class="status-badge ${categoryClass}">${isUnknown ? 'Please scan again' : result.warning ? 'Special handling required' : 'Correctly identified'}</span></article>`;
    $('analysisText').textContent = isUnknown ? 'Image is unclear. Please try a clearer view.' : result.warning ? 'This item needs a dedicated collection point.' : 'Material identified. Ready for the right bin.';
    addChatMessage('ecobin', result.response);
    showDustbinState(result.warning ? 'warning' : 'speaking', result.response, result.warning ? 'Special handling required' : 'EcoBin is speaking...');
    speakResponse(result.response);

    if (!isUnknown) {
      updateEcoPoints(result);
    }

    return;
  }

  state.lastCategory = result.key;
  $('resultArea').innerHTML = `<article class="result-card ${result.warning ? 'is-warning' : ''}"><div class="result-head"><span class="result-emoji">${result.emoji}</span><div><small>${result.warning ? 'SPECIAL HANDLING' : 'DETECTED MATERIAL'}</small><h3>${result.item}</h3></div></div><div class="result-info"><div><span>CATEGORY</span><strong>${result.key.toUpperCase()} / ${result.warning ? 'SPECIAL' : 'SORTABLE'}</strong></div><div><span>BIN</span><strong>${result.bin}</strong></div></div><p class="result-action"><strong>Recommended action:</strong> ${result.action}</p><span class="status-badge ${result.warning ? 'warning' : ''}">${result.warning ? '⚠ Special handling required' : '✓ Correctly identified'}</span></article>`;
  $('analysisText').textContent = result.warning ? 'This item needs a dedicated collection point.' : 'Material identified. Ready for the right bin.';
  addChatMessage('ecobin', result.response);
  showDustbinState(result.warning ? 'warning' : 'speaking', result.response, result.warning ? 'Special handling required' : 'EcoBin is speaking...');
  speakResponse(result.response);
  updateEcoPoints(result);
}

function updateEcoPoints(result) {
  state.points += result.points;
  state.actions += 1;
  $('pointsValue').textContent = state.points;
  $('impactScore').textContent = state.points;
  $('actionCount').textContent = state.actions;
  document.querySelector('.points-pill').classList.remove('points-bump');
  void document.querySelector('.points-pill').offsetWidth;
  document.querySelector('.points-pill').classList.add('points-bump');
  triggerPlantGrowth();
  showToast(result);
}

function triggerPlantGrowth() {
  const plant = $('plant');
  const stage = Math.min(4, Math.floor(state.actions / 2) + 1);
  plant.classList.remove('plant-stage-0', 'plant-stage-1', 'plant-stage-2', 'plant-stage-3', 'plant-stage-4');
  plant.classList.add(`plant-stage-${stage}`);
  $('seed').classList.add('glowing');
  $('impactMessage').textContent = state.actions === 1
    ? 'Great job! Your correct waste segregation is helping the planet.'
    : 'Your small actions are creating a bigger environmental impact.';
  window.setTimeout(() => plant.classList.add('breathing'), 900);
}

function showToast(result) {
  $('toastTitle').textContent = result.warning ? 'Responsible choice!' : 'Great job!';
  $('toastMessage').textContent = result.warning ? 'You found the right special-handling path.' : 'You correctly handled your waste.';
  $('toastPoints').textContent = `+${result.points}`;
  $('toast').classList.add('show');
  window.clearTimeout(showToast.timer);
  showToast.timer = window.setTimeout(() => $('toast').classList.remove('show'), 4000);
}


$('talkButton').addEventListener('click', startVoiceRecognition);
$('cameraButton').addEventListener('click', initializeCamera);
$('detectButton').addEventListener('click', detectWaste);
$('soundToggle').addEventListener('click', () => { state.voiceEnabled = !state.voiceEnabled; $('soundToggle').textContent = state.voiceEnabled ? '◒' : '◌'; $('soundToggle').setAttribute('aria-label', state.voiceEnabled ? 'Mute voice responses' : 'Enable voice responses'); });
$('imageUpload').addEventListener('change', (event) => { if (event.target.files?.length) { $('analysisText').textContent = `${event.target.files[0].name} loaded. Detecting...`; detectWaste(); } });
document.addEventListener('keydown', (event) => { if (event.code === 'Space' && event.target === document.body) { event.preventDefault(); startVoiceRecognition(); } });

// A later LLM API can replace handleUserSpeech while keeping the chat/state UI intact.
showDustbinState('idle', 'Hey there. Show me something you’re about to throw away, and I’ll help it find the right home.', 'Listening for your next question');
