from redis import Redis

r = Redis(host='localhost', port=6379, db=0)

print(r.ping())

r.set('nombre', 'Rafa')

print(r.get('Rafa'))

r.lpush('valen', 'Rafa', 'luca', 'joaco')
print(r.lrange('valen', 0, -1))