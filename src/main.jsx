import React from 'react';import {createRoot} from 'react-dom/client';import App from './App.jsx';import 'maplibre-gl/dist/maplibre-gl.css';import './style.css';import './mobile-ui.css';createRoot(document.getElementById('root')).render(<App/>);
if(import.meta.env.PROD&&'serviceWorker' in navigator)window.addEventListener('load',()=>navigator.serviceWorker.register('/sw.js').catch(()=>{}));
