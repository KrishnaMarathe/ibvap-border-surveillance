const sessionRaw = sessionStorage.getItem('ssbCommandSession');
let session = null;

if (!sessionRaw) {
  window.location.replace('index.html');
} else {
  try {
    session = JSON.parse(sessionRaw);
  } catch (_) {
    sessionStorage.removeItem('ssbCommandSession');
    window.location.replace('index.html');
  }
}

if (!session) {
  session = { role: 'bop', roleName: 'BOP / Field Unit', officerId: 'Officer', scopeName: 'Assigned BOP' };
}

const roleShort = {
  'force-hq': 'Force HQ',
  'frontier-hq': 'Frontier HQ',
  'state-command': 'State Command',
  'bop': 'BOP / Field Unit'
};

const officer = session.officerId || 'Officer';
const shortRole = roleShort[session.role] || session.roleName || 'Officer';
const scopeName = session.scopeName || session.bopId || session.state || session.frontier || 'Assigned Area';

document.getElementById('officerName').textContent = officer;
document.getElementById('officerRole').textContent = session.roleName || shortRole;
document.getElementById('avatarInitial').textContent = officer.charAt(0).toUpperCase();
document.getElementById('welcomeTitle').textContent = `${shortRole} Command Home`;
document.getElementById('scopeName').textContent = scopeName;

// Each account only sees modules allowed for its role.
document.querySelectorAll('[data-access]').forEach((button) => {
  const allowedRoles = button.dataset.access.split(',');
  if (!allowedRoles.includes(session.role)) button.hidden = true;
});

const moduleInfo = {
  cameras: {
    symbol: '▣', eyebrow: 'LIVE SURVEILLANCE', title: 'Live Cameras',
    description: 'View authorized camera feeds processed by the Python/OpenCV AI backend.',
    state: 'No real camera source is configured yet.'
  },
  tracking: {
    symbol: '↝', eyebrow: 'CROSS-CAMERA TRACKING', title: 'Multi-Camera Tracking',
    description: 'Correlate real person and vehicle detections across authorized cameras.',
    state: 'Tracks appear only after real detections are correlated.'
  },
  alerts: {
    symbol: '!', eyebrow: 'ALERT CENTRE', title: 'Alerts',
    description: 'Real Python-generated security and camera-health alerts appear here.',
    state: 'There are currently 0 real alerts.'
  },
  map: {
    symbol: '⌖', eyebrow: 'COMMAND MAP', title: 'Border Map',
    description: 'Open the live border map with authorized camera locations and real incident pins.',
    state: 'No fabricated operational BOP markers are displayed.'
  },
  incidents: {
    symbol: '≡', eyebrow: 'INCIDENT CENTRE', title: 'Incidents',
    description: 'Verified detection events will be stored here with time, camera, location, snapshot and incident status.',
    state: 'There are currently 0 real incidents.'
  },
  'camera-setup': {
    symbol: '+', eyebrow: 'CAMERA MANAGEMENT', title: 'Camera Setup',
    description: 'Authorized users will add RTSP, IP or USB camera sources here and assign them to the correct command area.',
    state: 'Camera configuration will be implemented in the camera setup step.'
  },
  reports: {
    symbol: '↗', eyebrow: 'REPORTS & ANALYTICS', title: 'Reports',
    description: 'Operational reports will use real incidents, detections and camera status from your authorized area.',
    state: 'Reports remain empty until real operational records exist.'
  },
  system: {
    symbol: '⌁', eyebrow: 'SYSTEM HEALTH', title: 'System Health',
    description: 'Shows Python/OpenCV camera connectivity, AI processing status and service health.',
    state: 'Command interface is ready; camera and AI services are not connected yet.'
  },
  users: {
    symbol: 'ID', eyebrow: 'ACCESS CONTROL', title: 'User Access',
    description: 'Force HQ will manage officer accounts, roles and assigned operational scope here.',
    state: 'Production authentication and account management will be added later.'
  }
};

const homeView = document.getElementById('homeView');
const moduleView = document.getElementById('moduleView');

function openModule(name) {
  if (name === 'cameras') {
    window.location.href = 'live-cameras.html';
    return;
  }
  if (name === 'tracking') {
    window.location.href = 'multi-camera.html';
    return;
  }
  if (name === 'alerts') {
    window.location.href = 'alerts.html';
    return;
  }
  if (name === 'map') {
    window.location.href = 'border-map.html';
    return;
  }
  if (name === 'incidents') {
    window.location.href = 'incidents.html';
    return;
  }
  if (name === 'camera-setup') {
    window.location.href = 'camera-setup.html';
    return;
  }
  if (name === 'system') {
    window.location.href = 'system-health.html';
    return;
  }
  if (name === 'reports') {
    window.location.href = 'reports.html';
    return;
  }
  const info = moduleInfo[name];
  if (!info) return;
  homeView.hidden = true;
  moduleView.hidden = false;
  document.getElementById('moduleSymbol').textContent = info.symbol;
  document.getElementById('moduleEyebrow').textContent = info.eyebrow;
  document.getElementById('moduleTitle').textContent = info.title;
  document.getElementById('moduleDescription').textContent = info.description;
  document.getElementById('moduleState').textContent = info.state;
  window.scrollTo({ top: 0, behavior: 'smooth' });
}



const frontierStatesForCameraCount={'Ranikhet':['Uttarakhand'],'Lucknow':['Uttar Pradesh'],'Patna':['Bihar'],'Siliguri':['West Bengal','Sikkim'],'Guwahati':['Assam'],'Tezpur':['Arunachal Pradesh']};
function authorizedCamera(c){if(session.role==='force-hq')return true;if(session.role==='state-command')return c.state===session.state;if(session.role==='frontier-hq')return(frontierStatesForCameraCount[session.frontier]||[]).includes(c.state);if(session.role==='bop')return c.state===session.state&&c.district===session.district&&c.bopId===session.bopId;return false}
function authorizedEvent(x){if(session.role==='force-hq')return true;if(session.role==='state-command')return x.state===session.state;if(session.role==='frontier-hq')return(frontierStatesForCameraCount[session.frontier]||[]).includes(x.state);if(session.role==='bop')return x.state===session.state&&x.district===session.district&&(x.bop===session.bopId||x.bopId===session.bopId);return false}
let statusTimer=null;
function returnToLogin(){if(statusTimer)clearInterval(statusTimer);sessionStorage.removeItem('ssbCommandSession');window.location.replace('index.html')}
async function refreshPythonStatus(){try{const responses=await Promise.all([fetch('/api/cameras'),fetch('/api/alerts?limit=1000'),fetch('/api/incidents?limit=1000'),fetch('/api/system-health')]);if(responses.some(r=>r.status===401)){returnToLogin();return}if(responses.some(r=>!r.ok))throw new Error('Unable to load operational status');const [cams,alerts,incidents,health]=await Promise.all(responses.map(r=>r.json()));const vc=cams.filter(authorizedCamera),va=alerts.filter(authorizedEvent),vi=incidents.filter(authorizedEvent);document.getElementById('configuredCameraBadge').textContent=vc.length;const open=va.filter(a=>a.status==='OPEN').length;document.getElementById('openAlertStatusCount').textContent=open;document.getElementById('alertCardCount').textContent=open;const ids=new Set(vc.map(c=>c.id));const vh=health.filter(h=>ids.has(h.camera.id));document.getElementById('activeCameraStatusCount').textContent=vh.filter(h=>h.status.feed==='ONLINE').length;document.getElementById('offlineCameraStatusCount').textContent=vh.filter(h=>['OFFLINE','STOPPED'].includes(h.status.feed)).length;const today=new Date().toLocaleDateString('en-CA');document.getElementById('incidentTodayStatusCount').textContent=vi.filter(i=>new Date(i.opened_at).toLocaleDateString('en-CA')===today).length}catch(e){console.warn('Python backend status unavailable',e)}}
document.querySelectorAll('.action-card').forEach((button)=>button.addEventListener('click',()=>openModule(button.dataset.module)));
document.getElementById('homeButton').addEventListener('click',()=>{moduleView.hidden=true;homeView.hidden=false;window.scrollTo({top:0,behavior:'smooth'})});
document.getElementById('logoutButton').addEventListener('click',async()=>{try{await fetch('/api/auth/logout',{method:'POST'})}finally{sessionStorage.removeItem('ssbCommandSession');window.location.href='index.html'}});
refreshPythonStatus();statusTimer=setInterval(refreshPythonStatus,3000);
