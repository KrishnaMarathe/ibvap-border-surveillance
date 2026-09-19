const passwordInput = document.getElementById('password');
const togglePassword = document.getElementById('togglePassword');
const loginForm = document.getElementById('loginForm');
const formMessage = document.getElementById('formMessage');
const accessLevel = document.getElementById('accessLevel');
const officerIdInput = document.getElementById('officerId');

const roleNames = {
  'force-hq': 'Force Headquarters',
  'frontier-hq': 'Frontier Headquarters',
  'state-command': 'State Command Centre',
  'bop': 'BOP / Field Unit'
};

togglePassword.addEventListener('click', () => {
  const hidden = passwordInput.type === 'password';
  passwordInput.type = hidden ? 'text' : 'password';
  togglePassword.textContent = hidden ? 'Hide' : 'Show';
  togglePassword.setAttribute('aria-label', hidden ? 'Hide password' : 'Show password');
});

loginForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  formMessage.classList.remove('ok');

  const role = accessLevel.value;
  const officerId = officerIdInput.value.trim().toUpperCase();
  const password = passwordInput.value;

  if (!role || !officerId || !password) {
    formMessage.textContent = 'Enter role, Officer ID and password.';
    return;
  }

  const button=loginForm.querySelector('button[type="submit"]');
  button.disabled=true; formMessage.textContent='Signing in…';
  try {
    const response=await fetch('/api/auth/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({officer_id:officerId,password})});
    if(!response.ok) throw new Error('Invalid Officer ID or password.');
    const account=await response.json();
    if(account.role!==role) throw new Error('Selected role does not match this Officer ID.');
    const scopeName=account.bop_id||account.district||account.state||account.frontier||(account.role==='force-hq'?'All authorized areas':'Assigned area');
    const session={role:account.role,roleName:roleNames[account.role],officerId:account.officer_id,frontier:account.frontier||'',state:account.state||'',district:account.district||'',bopId:account.bop_id||'',scopeName,signedInAt:new Date().toISOString()};
    sessionStorage.setItem('ssbCommandSession',JSON.stringify(session));
    window.location.href='dashboard.html';
  } catch(error) { formMessage.textContent=error.message||'Unable to sign in. Please try again.'; }
  finally { button.disabled=false; }
});
