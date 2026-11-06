import './index.css';
import { mountApp } from './App';

const root = document.getElementById('app');
if (!root) throw new Error('#app mount point missing');
mountApp(root);
