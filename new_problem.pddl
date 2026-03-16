(define (problem simplified-logistics-problem1)
  (:domain simplified-logistics-durative)
  
  (:objects
    city1 city2 city3 - location
    truck1 - truck
    package1 package2 - package
  )
  
  (:init
    (truck-location truck1 city1)
    (package-location package1 city1)
    (package-location package2 city2)
    
    (connected city1 city2)
    (connected city2 city3)
  )
  
  (:goal (and
    (package-location package1 city2)
    (package-location package2 city3)
  ))
  
  (:metric minimize (total-time))
)
