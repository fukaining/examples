#!/usr/bin/env python3

import json
import sqlite3
import sys

from dataclasses import dataclass
from vial import Vial, render_template

# Constants

try:
    HOST = sys.argv[1]
    PORT = int(sys.argv[2])
except IndexError:
    print(f'Usage: {sys.argv[0]} HOST PORT', file=sys.stderr)
    sys.exit(1)

# Classes

@dataclass
class Message:
    id:     int
    room:   str
    text:   str

    def json(self) -> dict:
        return {'id': self.id, 'room': self.room, 'text': self.text}

class Database:
    ''' Database: Stored in SQLite'''

    SQL_CREATE_MESSAGES = '''
    CREATE TABLE IF NOT EXISTS Messages(
        id          INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
        room        VARCHAR(20) NOT NULL,
        text        VARCHAR(500) NOT NULL
    )
    '''

    SQL_INSERT_ROOM_MESSAGE  = 'INSERT INTO Messages(room, text) VALUES (?, ?)'
    SQL_SELECT_ROOM_MESSAGES = 'SELECT id, room, text FROM Messages WHERE room=?'
    SQL_SELECT_ROOM_COUNT    = 'SELECT Count(*) FROM Messages WHERE room=?'
    SQL_SELECT_MESSAGE       = 'SELECT id, room, text FROM Messages WHERE id=?'
    SQL_UPDATE_MESSAGE       = 'UPDATE Messages SET text=? WHERE id=? RETURNING id, room, text'
    SQL_SELECT_ROOMS         = 'SELECT DISTINCT room FROM Messages'

    def __init__(self, path='doornote.db'):
        self.path = path
        self.conn = sqlite3.connect(self.path)

        with self.conn:
            cursor = self.conn.cursor()
            cursor.execute(self.SQL_CREATE_MESSAGES)

    def messages(self, room: str) -> list[str]:
        ''' Return messages associated with room. '''
        with self.conn:
            cursor = self.conn.cursor()
            cursor.row_factory = lambda c, r: Message(r[0], r[1], r[2])
            cursor.execute(self.SQL_SELECT_ROOM_MESSAGES, (room,))
            return cursor.fetchall()

    def append(self, room: str, message: str):
        ''' Add message to end of list associated with room. '''
        with self.conn:
            cursor = self.conn.cursor()
            cursor.execute(self.SQL_INSERT_ROOM_MESSAGE, (room, message))

    def count(self, room: str) -> int:
        ''' Return number of messages for room. '''
        with self.conn:
            cursor = self.conn.cursor()
            cursor.execute(self.SQL_SELECT_ROOM_COUNT, (room,))
            return cursor.fetchone()[0]

    def message(self, message_id: str) -> dict:
        with self.conn:
            cursor = self.conn.cursor()
            cursor.row_factory = lambda c, r: Message(r[0], r[1], r[2])
            cursor.execute(self.SQL_SELECT_MESSAGE, (message_id,))
            return cursor.fetchone()

    def update(self, message_id: str, message_text: str) -> dict:
        with self.conn:
            cursor = self.conn.cursor()
            cursor.row_factory = lambda c, r: Message(r[0], r[1], r[2])
            cursor.execute(self.SQL_UPDATE_MESSAGE, (message_text, message_id))
            return cursor.fetchone()

    def rooms(self) -> list[str]:
        with self.conn:
            cursor = self.conn.cursor()
            cursor.row_factory = lambda c, r: r[0]
            cursor.execute(self.SQL_SELECT_ROOMS)
            return cursor.fetchall()

# Globals

App = Vial(HOST, PORT, {'db': Database()})

# Handlers

@App.route('/room/([a-z]+-[0-9]{3})')
def doornote_room_list(request, room: str) -> str|dict:
    messages = App.db.messages(room)

    if request.query_data.get('format') == 'json':
        return {'room': room, 'messages': [m.json() for m in messages]}
    else:
        return render_template('room.html',
            room     = room,
            title    = f'Room: {room}',
            messages = ''.join(f'<li><a href="/message/{m.id}">{m.text}</a></li>' for m in messages)
        )

@App.route('/room/([a-z]+-[0-9]{3})', methods=['POST'])
def doornote_room_append(request, room: str) -> str|dict|int:
    message = request.form_data.get('message')
    if not message:
        return 403

    App.db.append(room, message)

    if request.form_data.get('format') == 'json':
        return {'room': room, 'count': App.db.count(room)}
    else:
        return doornote_room_list(request, room)

@App.route('/message/([0-9]+)')
def doornote_message_view(request, message_id: str) -> str|dict:
    message = App.db.message(message_id)

    if request.query_data.get('format') == 'json':
        return message.json()
    else:
        return render_template('message.html',
            title        = f'Message: {message.id}',
            message_id   = message.id,
            message_room = message.room,
            message_text = message.text,
        )

@App.route('/message/([0-9]+)', methods=['POST'])
def doornote_message_update(request, message_id: str) -> str|dict:
    message = App.db.update(message_id, request.form_data.get('message'))

    if request.query_data.get('format') == 'json':
        return message.json()
    else:
        return doornote_message_view(request, message_id)

@App.route('/')
def doornote_index(request) -> str|dict:
    rooms = App.db.rooms()

    if request.query_data.get('format') == 'json':
        return {'rooms': rooms}
    else:
        return render_template('index.html',
            rooms = ''.join(f'<li><a href="/room/{r}">{r}</a></li>' for r in rooms)
        )

@App.route('/css')
def doornote_css(request) -> tuple[str, int, str]:
    with open('stylesheet.css') as stream:
        css_string = stream.read()
    return css_string, 200, 'text/css'

# Main Execution

if __name__ == '__main__':
    App.run()
