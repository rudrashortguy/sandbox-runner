import React, {{ useState, useEffect }} from 'react';
import axios from 'axios';

const API = process.env.REACT_APP_API || 'http://localhost:8000';

function App() {{
  const [info, setInfo] = useState(null);

  useEffect(() => {{
    axios.get(`${{API}}/api/info`).then(r => setInfo(r.data)).catch(console.error);
  }}, []);

  return (
    <div style={{ padding: '2rem', fontFamily: 'system-ui, sans-serif' }}>
      <h1>{info?.name || 'Project'}</h1>
      <p>{info?.description || 'Loading...'}</p>
    </div>
  );
}}

export default App;
