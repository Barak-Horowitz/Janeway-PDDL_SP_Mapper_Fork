(define (problem nondurative-logistics-problem)
  (:domain nondurative-logistics-test)

  (:objects
    city1 city2 - location
    truck1 - truck
    package1 - package
  )

  (:init
    (truck-location truck1 city1)
    (package-location package1 city1)
    (connected city1 city2)
  )

  (:goal (and
    (package-location package1 city2)
  ))
)
