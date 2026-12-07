import React, { useState, useEffect, useRef } from 'react';
import './App.css';

// Simple dot component
const Dot = ({ active }) => (
  <div className={`dot ${active ? 'active' : ''}`} />
);

// Arrange dots in a simple female silhouette (head and shoulders)
const DotCharacter = ({ speaking }) => {
  // Define positions as array of [row, col]
  const positions = [
    // Head (5x5 grid)
    [0,2], [0,3], [1,1], [1,2], [1,3], [1,4], [2,0], [2,1], [2,2], [2,3], [2,4], [2,5],
    [3,1], [3,2], [3,3], [3,4], [4,2],
    // Shoulders
    [5,1], [5,2], [5,3], [5,4], [5,5],
    [6,0], [6,1], [6,2], [6,3], [6,4], [6,5], [6,6]
  ];

  // Determine grid size
  const rows = 7;
  const cols = 7;

  const grid = [];
  for (let r = 0; r < rows; r++) {
    const row = [];
    for (let c = 0; c < cols; c++) {
      const has = positions.some(p => p[0] === r && p[1] === c);
      row.push(has ? <Dot key={`${r}-${c}`} active={speaking} /> : <div key={`${r}-${c}`} className="empty" />);
    }
    grid.push(
      <div key={r} className="dot-row">
        {row}
      </div>
    );
  }

  return <div className="dot-character">{grid}</div>;
};

const App = () => {
  const [text, setText] = useState('');
  const [speaking, setSpeaking] = useState(false);
  const utteranceRef = useRef(null);

  const speak = () => {
    if (!text.trim()) return;
    const utter = new SpeechSynthesisUtterance(text);
    // Try to select a female voice
    const femaleVoices = window.speechSynthesis.getVoices().filter(v => /female|woman|girl/i.test(v.name));
    if (femaleVoices.length) utter.voice = femaleVoices[0];
    utter.onstart = () => setSpeaking(true);
    utter.onend = () => setSpeaking(false);
    utter.onerror = () => setSpeaking(false);
    window.speechSynthesis.speak(utter);
    utteranceRef.current = utter;
  };

  // Ensure voices are loaded (some browsers load asynchronously)
  useEffect(() => {
    if (typeof window !== 'undefined' && window.speechSynthesis) {
      if (window.speechSynthesis.getVoices().length === 0) {
        window.speechSynthesis.addEventListener('voiceschanged', () => {});
      }
    }
  }, []);

  return (
    <div className="app-container">
      <h1>AI Voice Dots</h1>
      <DotCharacter speaking={speaking} />
      <textarea
        rows={4}
        placeholder="Enter text for the AI voice..."
        value={text}
        onChange={e => setText(e.target.value)}
      />
      <button onClick={speak} disabled={speaking} className="speak-button">
        {speaking ? 'Speaking...' : 'Speak'}
      </button>
    </div>
  );
};

export default App;
