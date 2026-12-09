CREATE (u:User {name:"Jay"})

CREATE (o:Operation {
    name:"DegreesToRadians",
    input:180,
    result:3.14159
})

CREATE (u)-[:PERFORMED]->(o)

MATCH (u:User)-[:PERFORMED]->(o:Operation)
RETURN u,o;
