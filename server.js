const express = require('express');
const http = require('http');
const crypto = require('crypto');
const { Server } = require('socket.io');

const app = express();
const server = http.createServer(app);
const io = new Server(server);
app.use(express.static(__dirname + '/public'));

const SEATS = 8;
const rooms = new Map(); // id -> { name, host, seats: [] }
const clean = (s, d) => String(s || '').trim().slice(0, 30) || d;
const list = () => [...rooms].map(([id, r]) => ({
  id, name: r.name, host: r.host, count: r.seats.filter(Boolean).length
}));

function leave(socket) {
  const id = socket.data.room, room = rooms.get(id);
  if (!room) return;
  room.seats = room.seats.map(s => (s && s.id === socket.id ? null : s));
  socket.leave(id);
  socket.data.room = null;
  socket.to(id).emit('peer-left', socket.id);
  if (room.seats.some(Boolean)) io.to(id).emit('seats', room.seats);
  else rooms.delete(id);
  io.emit('rooms', list());
}

function join(socket, id, user, reply) {
  if (typeof reply !== 'function') return;
  leave(socket);
  const room = rooms.get(id);
  if (!room) return reply({ error: 'Room ta ar nei.' });
  const i = room.seats.indexOf(null);
  if (i === -1) return reply({ error: 'Room full, 8 ta seat-i bhorti.' });
  const peers = room.seats.filter(Boolean).map(s => s.id);
  room.seats[i] = { id: socket.id, user };
  socket.join(id);
  socket.data.room = id;
  reply({ name: room.name, peers });
  io.to(id).emit('seats', room.seats);
  io.emit('rooms', list());
}

io.on('connection', socket => {
  socket.emit('rooms', list());
  socket.on('create', (d, reply) => {
    const user = clean(d?.user, 'Guest');
    const id = crypto.randomUUID();
    rooms.set(id, { name: clean(d?.name, user + ' er room'), host: user, seats: Array(SEATS).fill(null) });
    join(socket, id, user, reply);
  });
  socket.on('join', (d, reply) => join(socket, d?.id, clean(d?.user, 'Guest'), reply));
  socket.on('signal', d => {
    const room = rooms.get(socket.data.room);
    if (room?.seats.some(s => s?.id === d?.to))
      io.to(d.to).emit('signal', { from: socket.id, data: d.data });
  });
  socket.on('leave', () => leave(socket));
  socket.on('disconnect', () => leave(socket));
});

server.listen(process.env.PORT || 3000, () => console.log('http://localhost:' + (process.env.PORT || 3000)));
