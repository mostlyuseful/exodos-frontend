import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import Gallery from './components/Gallery';
import TableView from './components/Table';
import GameDetail from './components/GameDetail';
import ViewToggle from './components/ViewToggle';

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Navigate to="/gallery" replace />} />
        <Route path="/gallery" element={<><div className="view-toggle-bar"><ViewToggle /></div><Gallery /></>} />
        <Route path="/table" element={<><div className="view-toggle-bar"><ViewToggle /></div><TableView /></>} />
        <Route path="/games/:id" element={<GameDetail />} />
      </Routes>
    </BrowserRouter>
  );
}
