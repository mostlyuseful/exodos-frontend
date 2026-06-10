import { useLocation, useNavigate } from 'react-router-dom';

export default function ViewToggle() {
  const location = useLocation();
  const navigate = useNavigate();

  const isTable = location.pathname === '/table';

  return (
    <div className="view-toggle">
      <button
        className={`view-btn ${!isTable ? 'view-active' : ''}`}
        onClick={() => navigate('/gallery' + location.search)}
      >
        ▦ Grid
      </button>
      <button
        className={`view-btn ${isTable ? 'view-active' : ''}`}
        onClick={() => navigate('/table' + location.search)}
      >
        ☰ List
      </button>
    </div>
  );
}
